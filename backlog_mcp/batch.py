"""batch.py: batch mode, which lets any tool run many calls in one MCP round trip.

A batch decorator gives a tool an `items` argument. Each item is a dict of the tool's own arguments; the tool runs once
for each item, and every result comes back in one answer, in the items' order. Arguments given at the top level are
defaults every item shares, so

    update_issues(status='Closed', items=[{'issue_keys': ['A-1'], 'comment': 'dup'},
                                          {'issue_keys': ['A-2'], 'comment': 'fixed'}])

closes both issues, with a different comment each, in one call. Each item is checked against the tool's own signature,
with the same pydantic model FastMCP checks a direct call with, and an item that fails never stops the others. This is
also the one place where an error becomes a tool's answer, {'error': message}, with any API key scrubbed out. Read
tools run their items at once; write tools run them one after another, so comments land in the order they were given.
"""

import functools
import inspect
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Any, Callable, Optional

from mcp import types as mcp_types
from mcp.server.fastmcp.utilities.func_metadata import func_metadata
from pydantic import Field, ValidationError

from . import config
from .api import scrub_secrets
from .json_names import ERROR_KEY, FAILED_KEY, IMAGE_KEY, IMAGES_KEY, RESULTS_KEY, TOTAL_KEY
from .structures.batched_tool import BatchedTool
from .structures.error import INVALID_ARGUMENTS, NOT_AN_OBJECT, TOO_MANY_ITEMS, UNKNOWN_ARGUMENT, Error

# The argument batch mode adds to every tool.
ITEMS_PARAMETER = "items"
# What the `items` argument's schema tells Claude.
ITEMS_DESCRIPTION_FORMAT = (
    "Batch mode: list of argument objects, one per call (keys = this tool's "
    "parameters), max {max_items}. Top-level arguments are defaults shared by every "
    "item. Returns {{'total', 'failed', 'results': [one result per item, in order]}}; "
    "a failed item's result is {{'error': ...}} and does not stop the others."
)
# The keys of one detail of a pydantic ValidationError: where it is, and what is wrong.
LOCATION_KEY = "loc"
MESSAGE_KEY = "msg"
# What a validation detail without a location is about.
ARGUMENTS_TEXT = "arguments"
# What separates the parts of a detail's location, and the details.
LOCATION_SEPARATOR = "."
DETAIL_SEPARATOR = "; "
# The key of a function's return annotation.
RETURN_ANNOTATION = "return"


def batch_in_parallel(tool: Callable) -> Callable:
    """Returns a read tool with an `items` argument, whose items run at once; it goes below `@mcp.tool()`."""
    return _add_batch_mode(tool, _run_items_in_parallel)


def batch_in_order(tool: Callable) -> Callable:
    """Returns a write tool with an `items` argument, whose items run one after another; it goes below `@mcp.tool()`."""
    return _add_batch_mode(tool, _run_items_in_order)


def _add_batch_mode(tool: Callable, run_items: Callable) -> Callable:
    """Returns the tool with an `items` argument, whose items run_items runs."""
    signature = inspect.signature(tool)
    batched_tool = _make_batched_tool(tool, signature)

    @functools.wraps(tool)
    def run_with_items(items: Optional[list] = None, **arguments):
        return _run_batch(batched_tool, run_items, items, arguments)

    required_names = batched_tool.get_required_names()
    _publish_signature(run_with_items, signature, required_names)
    return run_with_items


def _run_items_in_parallel(run_item: Callable, items: list) -> list:
    """Returns each item's result, in the items' order, running the items at once."""
    # Tools that act on several issue keys start threads of their own, which multiplies these, so there are few.
    batch_workers = config.SERVER_CONFIG.get_batch_workers()
    item_count = len(items)
    worker_count = min(item_count, batch_workers)
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = executor.map(run_item, items)
        return list(results)


def _run_items_in_order(run_item: Callable, items: list) -> list:
    """Returns each item's result, running the items one after another."""
    results = []
    for item in items:
        result = run_item(item)
        results.append(result)
    return results


def _make_batched_tool(tool: Callable, signature: inspect.Signature) -> BatchedTool:
    """Returns the tool with the model its arguments are checked against and the names of its parameters."""
    function_metadata = func_metadata(tool, structured_output=False)
    parameter_names = list(signature.parameters)
    required_names = []
    for parameter_name in parameter_names:
        parameter = signature.parameters[parameter_name]
        if parameter.default is inspect.Parameter.empty:
            required_names.append(parameter_name)
    batched_tool = BatchedTool()
    batched_tool.set_tool(tool)
    batched_tool.set_argument_model(function_metadata.arg_model)
    batched_tool.set_parameter_names(parameter_names)
    batched_tool.set_required_names(required_names)
    return batched_tool


def _run_batch(batched_tool: BatchedTool, run_items: Callable, items: Optional[list], shared_arguments: dict) -> Any:
    """Returns the answer to one call: the tool's own answer without items, else every item's result in an envelope."""
    if not items:
        return _call_tool(batched_tool, shared_arguments)
    max_items = config.SERVER_CONFIG.get_max_batch_items()
    item_count = len(items)
    if item_count > max_items:
        too_many_error = Error(TOO_MANY_ITEMS, f"at most {max_items}", f"got {item_count}")
        return _make_error_answer(too_many_error)
    run_item = functools.partial(_run_item, batched_tool, shared_arguments)
    results = run_items(run_item, items)
    return _make_envelope(results)


def _publish_signature(run_with_items: Callable, signature: inspect.Signature, required_names: list[str]) -> None:
    """Gives the batch tool the signature FastMCP publishes: the tool's own, with required arguments optional, and items."""
    # An item may give a required argument instead, so the schema cannot require it; a direct call that leaves one out
    # still gets {'error': '<name>: Field required'}.
    parameters = []
    tool_parameters = signature.parameters
    for parameter_name in tool_parameters:
        parameter = tool_parameters[parameter_name]
        if parameter_name in required_names:
            optional_annotation = Optional[parameter.annotation]
            parameter = parameter.replace(default=None, annotation=optional_annotation)
        parameters.append(parameter)
    items_parameter = _make_items_parameter()
    parameters.append(items_parameter)
    # A batch answers with a dict, or a list when images move out of it, so only a dict return annotation stays true
    # for structured output.
    return_annotation = inspect.Signature.empty
    if signature.return_annotation is dict:
        return_annotation = dict
    run_with_items.__signature__ = signature.replace(parameters=parameters, return_annotation=return_annotation)
    annotations = {}
    for parameter in parameters:
        annotations[parameter.name] = parameter.annotation
    if return_annotation is dict:
        annotations[RETURN_ANNOTATION] = dict
    run_with_items.__annotations__ = annotations


def _call_tool(batched_tool: BatchedTool, arguments: dict) -> Any:
    """Returns the tool's answer to one call, or {'error': message} when the arguments are wrong or the tool fails."""
    # A required argument given as None is left out, so the error names it as missing.
    required_names = batched_tool.get_required_names()
    given_arguments = {}
    for argument_name in arguments:
        value = arguments[argument_name]
        if argument_name in required_names and value is None:
            continue
        given_arguments[argument_name] = value
    argument_model = batched_tool.get_argument_model()
    try:
        validated_model = argument_model.model_validate(given_arguments)
    except ValidationError as error:
        description = _describe_validation_error(error)
        invalid_error = Error(INVALID_ARGUMENTS, description)
        return _make_error_answer(invalid_error)
    validated_arguments = validated_model.model_dump_one_level()
    tool = batched_tool.get_tool()
    try:
        return tool(**validated_arguments)
    except Exception as error:
        # Every error a tool raises becomes its answer here, and nowhere else.
        return _make_error_answer(error)


def _make_error_answer(error: Exception) -> dict:
    """Returns a tool's answer for an error: {'error': message}, with any API key scrubbed out."""
    message = scrub_secrets(error)
    return {ERROR_KEY: message}


def _run_item(batched_tool: BatchedTool, shared_arguments: dict, item: Any) -> Any:
    """Returns one item's result: the tool's answer to the shared arguments with the item's own over them."""
    if not isinstance(item, dict):
        not_object_error = Error(NOT_AN_OBJECT)
        return _make_error_answer(not_object_error)
    parameter_names = batched_tool.get_parameter_names()
    unknown_names = []
    for argument_name in item:
        if argument_name not in parameter_names:
            unknown_names.append(argument_name)
    if unknown_names:
        unknown_error = Error(UNKNOWN_ARGUMENT, unknown_names, f"valid: {parameter_names}")
        return _make_error_answer(unknown_error)
    item_arguments = dict(shared_arguments)
    item_arguments.update(item)
    return _call_tool(batched_tool, item_arguments)


def _make_envelope(results: list) -> Any:
    """Returns the items' results as {'total', 'failed', 'results'}, followed by their images when there are any."""
    # get_attachments and manage_files' view answer with images. Left in the JSON they would become base64 text, so
    # each moves into a content block after the envelope, and its result says {'image': n}: the n-th block.
    envelope_results = []
    images = []
    for result in results:
        result_images = _list_images(result)
        if not result_images:
            envelope_results.append(result)
            continue
        first_number = len(images) + 1
        image_count = len(result_images)
        placeholder = _make_image_placeholder(first_number, image_count)
        envelope_results.append(placeholder)
        images.extend(result_images)
    failed_count = _count_failures(envelope_results)
    total_count = len(envelope_results)
    envelope = {TOTAL_KEY: total_count, FAILED_KEY: failed_count, RESULTS_KEY: envelope_results}
    if not images:
        return envelope
    return [envelope] + images


def _describe_validation_error(error: ValidationError) -> str:
    """Returns a pydantic ValidationError as one line: each wrong argument and what is wrong with it."""
    descriptions = []
    details = error.errors()
    for detail in details:
        location_parts = []
        for location_part in detail[LOCATION_KEY]:
            location_text = str(location_part)
            location_parts.append(location_text)
        location = LOCATION_SEPARATOR.join(location_parts) or ARGUMENTS_TEXT
        message = detail[MESSAGE_KEY]
        descriptions.append(f"{location}: {message}")
    return DETAIL_SEPARATOR.join(descriptions)


def _make_items_parameter() -> inspect.Parameter:
    """Returns the `items` parameter, with the description its schema shows Claude."""
    max_items = config.SERVER_CONFIG.get_max_batch_items()
    description = ITEMS_DESCRIPTION_FORMAT.format(max_items=max_items)
    items_field = Field(description=description)
    annotation = Annotated[Optional[list[dict[str, Any]]], items_field]
    return inspect.Parameter(ITEMS_PARAMETER, inspect.Parameter.POSITIONAL_OR_KEYWORD, default=None, annotation=annotation)


def _list_images(result: Any) -> list:
    """Returns the image blocks of a result that is a list of content blocks; none for any other result."""
    if not isinstance(result, list):
        return []
    images = []
    for block in result:
        if isinstance(block, mcp_types.ImageContent):
            images.append(block)
    return images


def _make_image_placeholder(first_number: int, image_count: int) -> dict:
    """Returns what stands in a result's place for its images: the number of each image block after the envelope."""
    if image_count == 1:
        return {IMAGE_KEY: first_number}
    last_number = first_number + image_count - 1
    number_range = range(first_number, last_number + 1)
    return {IMAGES_KEY: list(number_range)}


def _count_failures(results: list) -> int:
    """Returns how many results are {'error': message}."""
    failed_count = 0
    for result in results:
        if isinstance(result, dict) and ERROR_KEY in result:
            failed_count = failed_count + 1
    return failed_count
