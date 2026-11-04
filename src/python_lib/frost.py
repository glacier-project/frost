# Utility file to load all the necessary modules, libraries, and environment settings for the Frost environment.

import logging
import yaml
import os 
import sys
import importlib
import time

for file in os.listdir(os.path.dirname(__file__)):
    if file.startswith("LinguaFranca") and file.endswith(".so"):
        base_name = file[:-3]  
        base_module = importlib.import_module(base_name)
        break

from time_utils import TimePrecision, convert_time_float, convert_time
from l_formatter import LFormatter    
from machine_data_model.protocols.frost_v1.frost_message import FrostMessage
from machine_data_model.protocols.frost_v1.frost_message_builder import FrostMessageBuilder
from machine_data_model.protocols.frost_v1.frost_header import MsgType, MsgNamespace, ProtocolMsgName, FrostHeader, MethodMsgName, VariableMsgName
from machine_data_model.protocols.frost_v1.frost_payload import VariablePayload, ProtocolPayload, MethodPayload, ErrorPayload, SubscriptionPayload, ErrorMessages, ErrorCode
from machine_data_model.protocols.frost_v1.frost_protocol_mng import FrostProtocolMng
from machine_data_model.builder.data_model_builder import DataModelBuilder
from machine_data_model.protocols.protocol_mng import Message
from machine_data_model.nodes.method_node import MethodNode, AsyncMethodNode
from machine_data_model.nodes.composite_method.composite_method_node import CompositeMethodNode
from machine_data_model.nodes.variable_node import NumericalVariableNode, StringVariableNode, BooleanVariableNode, ObjectVariableNode
from machine_data_model.nodes.folder_node import FolderNode
from machine_data_model.utils.timestamp import set_timestamp_provider
from machine_data_model.nodes.subscription.variable_subscription import VariableSubscription, DataChangeSubscription, RangeSubscription

def _program_config():
    '''Return the YAML in resources/, resources/config/ or config/ named after the program, else resources/frost_config.yml.

    Names match without underscores and case: program FmuGroup loads resources/fmu_group.yml.
    '''
    program = os.path.splitext(os.path.basename(sys.argv[0]))[0].lower()
    for folder in ("resources", os.path.join("resources", "config"), "config"):
        if not os.path.isdir(folder):
            continue
        for file in sorted(os.listdir(folder)):
            name, extension = os.path.splitext(file)
            if extension == ".yml" and name.replace("_", "").lower() == program:
                return os.path.join(folder, file)
    return "resources/frost_config.yml"

# load configuration file: FROST_CONFIG, else the one named after the program
FROST_CONFIG = os.environ.get("FROST_CONFIG") or _program_config()

# if the file does not exist, use a default configuration
if not os.path.isfile(FROST_CONFIG):
    FROST_CONFIG = {
        "time_precision": "NSECS",
        "logging_level": "WARNING"
    }
else:
    with open(FROST_CONFIG) as config_file:
        FROST_CONFIG = yaml.safe_load(config_file)

TIME_PRECISION = TimePrecision[FROST_CONFIG["time_precision"]]
LOGGING_LEVEL = FROST_CONFIG["logging_level"].upper()

# setup logging
handler = logging.StreamHandler()
handler.setFormatter(LFormatter(base_module.time.logical_elapsed, TIME_PRECISION, lf_physical_elapsed=base_module.time.physical_elapsed))
logger = logging.getLogger()
logger.setLevel(LOGGING_LEVEL)
# Add the handler only if it hasn't been added yet
if not any(isinstance(h, logging.StreamHandler) for h in logger.handlers):
    logger.addHandler(handler)

# Setup timestamp callback 
timestamp_ns = time.time_ns()
set_timestamp_provider(lambda: timestamp_ns + base_module.time.physical_elapsed())

def is_target_valid(message: tuple[int, FrostMessage], target: str) -> bool:
    """
    Check whether a message is addressed to the given target; used as a reactor message filter.

    Args:
        message (tuple[int, FrostMessage]): Received message; element 1 is the FrostMessage.
        target (str): Reactor name to compare against.
    """
    message_target = message[1].target
    return message_target == target

