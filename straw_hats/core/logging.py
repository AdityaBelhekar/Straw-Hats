import sys
import loguru
from pathlib import Path
from loguru import logger

# Remove default handlers
logger.remove()


def configure_logging(dev_mode: bool = False) -> None:
    """Configure the Loguru logging system for Straw-Hats."""

    log_dir = Path.home() / ".straw_hats" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "ship_{time:YYYY-MM-DD}.log"

    log_format = "{time:HH:mm:ss} | {level:<8} | {name}:{line} | {message}"

    # File handler (always captures DEBUG and above)
    logger.add(
        log_file, format=log_format, level="DEBUG", rotation="1 day", retention="7 days"
    )

    # Console handler
    level = "DEBUG" if dev_mode else "WARNING"
    logger.add(sys.stderr, format=log_format, level=level)


def setup_logging(debug: bool = False) -> None:
    """Alias for configure_logging — used by Gateway."""
    configure_logging(dev_mode=debug)


def get_logger(name: str) -> "loguru.Logger":
    """Get a logger bound to a specific module name."""
    return logger.bind(name=name)


# Expose a default configured instance internally if needed early
configure_logging(dev_mode=True)
