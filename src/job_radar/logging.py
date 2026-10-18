from job_radar.config import get_settings

import logging
import sys


def setup_logging()-> None:
    settings = get_settings()
    
    logging.basicConfig(
        level=logging.DEBUG if settings.debug else logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
        stream=sys.stderr,

    )
