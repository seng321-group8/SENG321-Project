"""Domain errors. Each carries the HTTP status the API layer must return (NFR-06)."""


class DomainError(Exception):
    status_code = 400
    code = "BAD_REQUEST"
    default_message = "Geçersiz istek."

    def __init__(self, message=None):
        self.message = message or self.default_message
        super().__init__(self.message)


class InvalidProfile(DomainError):
    status_code = 400
    code = "INVALID_PROFILE"
    default_message = "Profil bilgileri geçersiz."


class NotYourAdvisor(DomainError):
    status_code = 403
    code = "NOT_YOUR_ADVISOR"
    default_message = "Yalnızca kendi danışmanınızın ofis saatlerinden randevu alabilirsiniz."


class InvalidMeetingType(DomainError):
    status_code = 400
    code = "INVALID_MEETING_TYPE"
    default_message = "Görüşme tipi online veya in_person olmalıdır."


class SlotInPast(DomainError):
    status_code = 400
    code = "SLOT_IN_PAST"
    default_message = "Geçmiş bir ofis saatine randevu alınamaz."


class SlotUnavailable(DomainError):
    status_code = 409
    code = "SLOT_UNAVAILABLE"
    default_message = "Bu ofis saati dilimi dolu."


class ActiveAppointmentExists(DomainError):
    status_code = 409
    code = "ACTIVE_APPOINTMENT_EXISTS"
    default_message = "Zaten aktif bir randevunuz var."


class ActorNotAllowed(DomainError):
    status_code = 403
    code = "ACTOR_NOT_ALLOWED"
    default_message = "Bu işlemi yapma yetkiniz yok."


class InvalidTransition(DomainError):
    status_code = 409
    code = "INVALID_TRANSITION"
    default_message = "Randevu bu durumdayken bu işlem yapılamaz."


class ReasonRequired(DomainError):
    status_code = 400
    code = "REASON_REQUIRED"
    default_message = "İptal için gerekçe yazmalısınız."


class MeetingLinkRequired(DomainError):
    status_code = 400
    code = "MEETING_LINK_REQUIRED"
    default_message = "Online randevuyu onaylamak için görüşme bağlantısı gerekli."


class NotFound(DomainError):
    status_code = 404
    code = "NOT_FOUND"
    default_message = "Kayıt bulunamadı."


class CancellationWindowClosed(DomainError):
    status_code = 409
    code = "CANCELLATION_WINDOW_CLOSED"
    default_message = "Görüşmeye 30 dakika veya daha az kaldığı için randevu iptal edilemez."


class OnlineNotOffered(DomainError):
    status_code = 409
    code = "ONLINE_NOT_OFFERED"
    default_message = "Bu danışman online görüşme sunmuyor."


class InvalidOfficeHour(DomainError):
    status_code = 400
    code = "INVALID_OFFICE_HOUR"
    default_message = "Ofis saati geçersiz."


class OfficeHourOverlap(DomainError):
    status_code = 409
    code = "OFFICE_HOUR_OVERLAP"
    default_message = "Bu ofis saati mevcut bir ofis saatiyle çakışıyor."


class SlotHasAppointments(DomainError):
    status_code = 409
    code = "SLOT_HAS_APPOINTMENTS"
    default_message = "Bu ofis saatine bağlı randevu var, silinemez."


class InvalidAdvisorProfile(DomainError):
    status_code = 400
    code = "INVALID_ADVISOR_PROFILE"
    default_message = "Danışman profili geçersiz."
