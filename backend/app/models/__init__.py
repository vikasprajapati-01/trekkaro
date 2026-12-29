from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.booking import Booking, PaymentEvent
from app.models.participant import Participant
from app.models.planned_trek import PlannedTrek
from app.models.itinerary_stop import ItineraryStop
from app.models.planned_trek_participant import PlannedTrekParticipant
from app.models.review import Review
from app.models.wishlist import Wishlist
from app.models.planned_trek_like import PlannedTrekLike
from app.models.trek_embedding import TrekEmbedding

# Importing the package registers these tables with SQLAlchemy and Alembic.
__all__ = [
    "User", "RefreshToken", "Trek", "TrekBatch", "Booking", "PaymentEvent",
    "Participant", "PlannedTrek", "ItineraryStop", "PlannedTrekParticipant",
    "Review", "Wishlist", "PlannedTrekLike", "TrekEmbedding",
]
