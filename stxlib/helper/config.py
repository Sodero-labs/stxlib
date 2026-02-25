import os
import yaml
from typing import Any, Dict, Optional

# Define a custom Dumper to improve readability of the generated YAML file.
class _ReadableDumper(yaml.SafeDumper):
    """
    Custom YAML Dumper that adds a line break between top-level keys.
    This makes the configuration file easier for humans to read.
    """
    def write_line_break(self, data: Optional[Any] = None) -> None:
        super().write_line_break(data)
        
        # Add an extra newline if we are at the top level indentation.
        if len(self.indents) == 1:
            super().write_line_break()


class Config:
    """
    Configuration management class that handles loading, saving, and accessing 
    YAML configuration files.
    """

    def __init__(self, config_file_path: str, default_config_path: Optional[str] = None) -> None:
        """
        Initialize the Config object.

        Args:
            config_file_path (str): The path to the user's configuration file.
            default_config_path (Optional[str]): The path to the default configuration template.
        """
        self._config_file_path = config_file_path
        self._default_config_path = default_config_path
        self._config_data: Dict[str, Any] = {}
        self._default_config_data: Dict[str, Any] = {}

        # Load default config data if provided
        if default_config_path is not None and os.path.isfile(default_config_path):
            try:
                with open(default_config_path, 'r', encoding='utf-8') as file:
                    self._default_config_data = yaml.safe_load(file) or {}
            except yaml.YAMLError as e:
                print(f"Error parsing default config file: {e}")

    def load_config(self) -> None:
        """
        Loads the configuration from the file.
        If the file does not exist, it creates one using the default configuration data.
        """
        if os.path.isfile(self._config_file_path):
            try:
                with open(self._config_file_path, 'r', encoding='utf-8') as file:
                    self._config_data = yaml.safe_load(file) or {}
            except yaml.YAMLError as e:
                print(f"Error parsing config file: {e}")
                self._config_data = {}
        else:
            # If config file doesn't exist, initialize with default data
            self._config_data = self._default_config_data.copy()
            # Create the directory if it doesn't exist
            os.makedirs(os.path.dirname(self._config_file_path), exist_ok=True)
            
            with open(self._config_file_path, 'w', encoding='utf-8') as file:
                yaml.dump(
                    self._default_config_data, 
                    file, 
                    Dumper=_ReadableDumper, 
                    default_flow_style=False, 
                    sort_keys=False
                )
            self.save_config()

    def save_config(self) -> None:
        """
        Saves the current configuration data to the file.
        """
        try:
            os.makedirs(os.path.dirname(self._config_file_path), exist_ok=True)
            with open(self._config_file_path, 'w', encoding='utf-8') as file:
                yaml.dump(
                    self._config_data, 
                    file, 
                    Dumper=_ReadableDumper, 
                    default_flow_style=False, 
                    sort_keys=False
                )
        except (IOError, yaml.YAMLError) as e:
            print(f"Failed to save config: {e}")

    def set_config_value(self, value: Any, *keys: str) -> None:
        """
        Sets a value in the configuration dictionary using a sequence of keys.
        """
        _set_dict_value(self._config_data, value, *keys)

    def get_config_value(self, *keys: str) -> Any:
        """
        Retrieves a value from the configuration dictionary using a sequence of keys.
        Returns None if the key path does not exist.
        """
        return _get_dict_value(self._config_data, *keys)

    def get_root_path(self) -> str:
        """
        Retrieves the 'root' path from the configuration.
        Assumes structure: path -> root
        """
        try:
            root_path = self._config_data['path']['root']
            return os.path.join(root_path)
        except KeyError:
            raise KeyError("Configuration key ['path']['root'] not found.")

    def get_userdata_path(self) -> str:
        """
        Retrieves the 'userdata' path from the configuration.
        Assumes structure: path -> userdata
        """
        try:
            userdata_path = self._config_data['path']['userdata']
            return os.path.join(userdata_path)
        except KeyError:
            raise KeyError("Configuration key ['path']['userdata'] not found.")

_default_config_data = {}

# Helper functions (Module level)

def _get_dict_value(dictionary: Dict[str, Any], *keys: str) -> Any:
    """
    Recursive helper to get a value from a nested dictionary.
    """
    if not isinstance(dictionary, dict):
        return None
        
    if len(keys) == 1:
        return dictionary.get(keys[0])
    
    current_key = keys[0]
    if current_key in dictionary:
        return _get_dict_value(dictionary[current_key], *keys[1:])
    else:
        return None


def _set_dict_value(dictionary: Dict[str, Any], value: Any, *keys: str) -> None:
    """
    Recursive helper to set a value in a nested dictionary.
    Creates intermediate dictionaries if they do not exist.
    """
    if len(keys) == 1:
        dictionary[keys[0]] = value
    else:
        current_key = keys[0]
        if current_key not in dictionary or not isinstance(dictionary[current_key], dict):
            dictionary[current_key] = {}
        _set_dict_value(dictionary[current_key], value, *keys[1:])
