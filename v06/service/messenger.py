

from data import crawler, db_manager
from models import Site


def message(site:Site):

    current = crawler.get_current(site)
    new_notices = db_manager.get_new(site, current)



    for new in new_notices:
            7