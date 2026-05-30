import logging
import logging.config


def custom_config(logging_settings):
    """Hook To add action after Django Loads Logger Dict in Settings"""
    # Apply normal config dict
    logging.config.dictConfig(logging_settings)

    # Start the async queue listener after the logging dict is applied
    async_logger = logging.getHandlerByName("async_queue")

    if async_logger:
        async_logger.start_listener()
    else:
        logging.warning("async_queue handler not found in logging config")
