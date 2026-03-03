from data import db_manager
from models import User

def register_user(user:User):
    db_manager.create_user(user)


def get_user(user_id:int)->User:
    return db_manager.read_one_user(user_id)