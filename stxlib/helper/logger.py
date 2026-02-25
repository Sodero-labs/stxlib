import os
import sys
import datetime
import logging
from logging.handlers import RotatingFileHandler
from typing import Optional, Dict

from rich.console import Console

from .message import generate_exception_message, generate_failed_message

# Maps string log levels to internal integer priorities for custom filtering.
_LEVEL_PRIORITY_MAP: Dict[str, int] = {
    'DEBUG': 0,
    'INFO': 1,
    'WARNING': 2,
    'ERROR': 3
}

# Maps log levels to Rich console colors.
_CONSOLE_LOGGER_COLOR_MAP: Dict[str, str] = {
    'DEBUG': 'white',
    'INFO': 'cyan',
    'WARNING': 'orange1',
    'ERROR': 'red',
}

# Suppress noisy logs from third-party libraries like asyncio.
logging.getLogger("asyncio").setLevel(logging.WARNING)


class Logger:
    """
    A logger wrapper that supports both console output (via Rich) 
    and rotating file logs (via standard logging).
    """

    def __init__(
        self,
        *,
        name: str,
        level: str = 'DEBUG',
        flag_use_console: bool = True,
        flag_use_file: bool = True,
        log_file_folder: str = './',
        log_file_max_size: int = 1024 * 50,  # 50KB
        log_file_max_count: int = 1
    ) -> None:
        """
        Initialize the Logger instance.

        Args:
            name (str): The name of the logger instance.
            level (str): The minimum logging level ('DEBUG', 'INFO', 'WARNING', 'ERROR').
            flag_use_console (bool): If True, output logs to the console using Rich.
            flag_use_file (bool): If True, save logs to a rotating file.
            log_file_folder (str): The directory where log files will be saved.
            log_file_max_size (int): Max size of a single log file in bytes.
            log_file_max_count (int): Number of backup log files to keep.
        """
        self._logger_name = name
        self._file_logger = logging.getLogger(name)

        # Mapping for standard logging methods
        self._file_logger_function_map = {
            'DEBUG': self._file_logger.debug,
            'INFO': self._file_logger.info,
            'WARNING': self._file_logger.warning,
            'ERROR': self._file_logger.error,
        }

        self._console = Console()
        self._use_console = flag_use_console
        self._use_file = flag_use_file
        
        # Determine internal priority level
        self._level_priority = _LEVEL_PRIORITY_MAP.get(level.upper(), 0)

        # File logging configuration
        self._log_file_folder = log_file_folder
        self._log_file_name = f'{self._logger_name}.log'
        self._log_file_max_size = log_file_max_size
        self._log_file_max_count = log_file_max_count

        try:
            # Initialize file logger using the string level (e.g., 'DEBUG')
            if not self._initialize_file_logger(level.upper()):
                # Print to stderr to avoid polluting stdout
                print(generate_failed_message('initializing logger'), file=sys.stderr)
        except Exception as e:
            print(generate_exception_message('initializing logger'), file=sys.stderr)
            print(e, file=sys.stderr)

    def _log(self, level_name: str, message: str) -> None:
        """
        Internal method to handle the actual logging dispatch.

        Args:
            level_name (str): The severity level ('DEBUG', 'INFO', etc.).
            message (str): The formatted message string.
        """
        current_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 1. Console Output
        if self._use_console:
            color = _CONSOLE_LOGGER_COLOR_MAP.get(level_name, 'white')
            self._console.print(
                f"{current_time} [{color}][{level_name}][/{color}] {message}"
            )

        # 2. File Output
        if self._use_file:
            log_func = self._file_logger_function_map.get(level_name)
            if log_func:
                log_func(f'{current_time} [{level_name}] {message}')

    def _initialize_file_logger(self, level_name: str) -> bool:
        """
        Sets up the RotatingFileHandler for the logger.
        
        Args:
            level_name (str): The logging level as a string.

        Returns:
            bool: True if initialization was successful, False otherwise.
        """
        # Ensure log directory exists
        if not os.path.exists(self._log_file_folder):
            try:
                os.makedirs(self._log_file_folder)
            except OSError as e:
                print(f"Error creating log directory: {e}", file=sys.stderr)
                print(generate_exception_message("making folder"), file=sys.stderr)
                return False

        if self._use_file:
            # Check for existing RotatingFileHandler to prevent duplication
            has_rotating_handler = any(
                isinstance(h, RotatingFileHandler) for h in self._file_logger.handlers
            )

            if not has_rotating_handler:
                try:
                    file_path = os.path.join(self._log_file_folder, self._log_file_name)
                    file_handler = RotatingFileHandler(
                        file_path,
                        maxBytes=self._log_file_max_size,
                        backupCount=self._log_file_max_count,
                        encoding='utf-8'
                    )

                    # Convert string level to logging constant (e.g., 'DEBUG' -> 10)
                    # Defaults to logging.DEBUG if not found
                    log_level_constant = getattr(logging, level_name, logging.DEBUG)

                    self._file_logger.setLevel(log_level_constant)
                    file_handler.setLevel(log_level_constant)
                    
                    self._file_logger.addHandler(file_handler)
                except Exception as e:
                    print(f"Failed to setup file handler: {e}", file=sys.stderr)
                    return False

        return True

    def debug(self, subject: Optional[str] = None, message: str = "") -> None:
        """Logs a debug message."""
        if self._level_priority <= _LEVEL_PRIORITY_MAP['DEBUG']:
            # Format: "Subject : Message" or just "Message"
            text = f'{subject} : {message}' if subject else message
            self._log('DEBUG', text)

    def info(self, subject: Optional[str] = None, message: str = "") -> None:
        """Logs an info message."""
        if self._level_priority <= _LEVEL_PRIORITY_MAP['INFO']:
            text = f'{subject} : {message}' if subject else message
            self._log('INFO', text)

    def warning(self, subject: Optional[str] = None, message: str = "") -> None:
        """Logs a warning message."""
        if self._level_priority <= _LEVEL_PRIORITY_MAP['WARNING']:
            text = f'{subject} : {message}' if subject else message
            self._log('WARNING', text)

    def error(self, subject: Optional[str] = None, message: str = "") -> None:
        """Logs an error message."""
        if self._level_priority <= _LEVEL_PRIORITY_MAP['ERROR']:
            text = f'{subject} : {message}' if subject else message
            self._log('ERROR', text)


def get_default_logger() -> Logger:
    """
    Factory function to retrieve a default configured logger.
    
    Returns:
        Logger: A new Logger instance with default settings.
    """
    return Logger(name='DEFAULT_LOGGER')