import logging
from logging.config import dictConfig

LOG_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "[%(asctime)s] [%(levelname)s] %(name)s - %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
        },
        "file": {
            "class": "logging.FileHandler",
            "formatter": "default",
            "filename": "logs/app.log",  # create logs/ dir if needed
        }
    },
    "root": {
        "level": "INFO",
        "handlers": ["console", "file"]
    },
}

def setup_logger():
    dictConfig(LOG_CONFIG)
    return logging.getLogger("fastapi_app")
