import random
import uuid
from typing import List

# Private lists of words used to generate friendly names.
_adjectives: List[str] = [
    'nostalgic',
    'happy',
    'sad',
    'angry',
    'peaceful',
    'eager',
    'brave',
    'mighty',
    'gentle',
    'quiet'
]

_names: List[str] = [
    'bear',
    'lion',
    'tiger',
    'eagle',
    'dolphin',
    'panda',
    'wolf',
    'fox',
    'rabbit',
    'hawk'
]

def generate_random_friendly_name_id() -> str:
    """
    Generates a random friendly name ID by combining an adjective and a name.
    
    Returns:
        str: A string in the format 'adjective_name' (e.g., 'happy_lion').
    """
    adjective = random.choice(_adjectives)
    name = random.choice(_names)
    return f'{adjective}_{name}'


def generate_random_uuid4_id() -> uuid.UUID:
    """
    Generates a random UUID version 4.
    
    Returns:
        uuid.UUID: A random UUID object. (Cast to str() if a string is needed)
    """
    return uuid.uuid4()