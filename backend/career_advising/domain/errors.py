"""Domain errors. Each carries the HTTP status the API layer must return (NFR-06)."""


class DomainError(Exception):
    status_code = 400
    code = "bad_request"
    default_message = "Geçersiz istek."

    def __init__(self, message=None, details=None):
        self.message = message or self.default_message
        self.details = details  # optional list of {"field": ..., "message": ...}
        super().__init__(self.message)


class InvalidProfile(DomainError):
    status_code = 400
    code = "invalid_profile"
    default_message = "Profil bilgileri geçersiz."


class NotYourAdvisor(DomainError):
    status_code = 403
    code = "not_your_advisor"
    default_message = "Yalnızca kendi danışmanınızın ofis saatlerinden randevu alabilirsiniz."


class InvalidMeetingType(DomainError):
    status_code = 400
    code = "invalid_meeting_type"
    default_message = "Görüşme tipi ONLINE veya IN_PERSON olmalıdır."


class SlotInPast(DomainError):
    status_code = 400
    code = "slot_in_past"
    default_message = "Geçmiş bir ofis saatine randevu alınamaz."


class SlotUnavailable(DomainError):
    status_code = 409
    code = "slot_unavailable"
    default_message = "Bu ofis saati dilimi dolu."


class ActiveAppointmentExists(DomainError):
    status_code = 409
    code = "active_appointment_exists"
    default_message = "Zaten aktif bir randevunuz var."


class ActorNotAllowed(DomainError):
    status_code = 403
    code = "actor_not_allowed"
    default_message = "Bu işlemi yapma yetkiniz yok."


class InvalidTransition(DomainError):
    status_code = 409
    code = "invalid_transition"
    default_message = "Randevu bu durumdayken bu işlem yapılamaz."


class ReasonRequired(DomainError):
    status_code = 400
    code = "reason_required"
    default_message = "İptal için gerekçe yazmalısınız."


class MeetingLinkRequired(DomainError):
    status_code = 400
    code = "meeting_link_required"
    default_message = "Online randevuyu onaylamak için görüşme bağlantısı gerekli."


class NotFound(DomainError):
    status_code = 404
    code = "not_found"
    default_message = "Kayıt bulunamadı."


# --- Authentication and authorization (#87). Codes follow openapi.yaml (upper-case) ---

class ValidationFailed(DomainError):
    status_code = 400
    code = "VALIDATION_ERROR"
    default_message = "The request could not be validated."


class EmailDomainNotAllowed(DomainError):
    status_code = 400
    code = "EMAIL_DOMAIN_NOT_ALLOWED"
    default_message = "Only ankarabilim.edu.tr e-mail addresses can register."


class StudentEmailFormatInvalid(DomainError):
    status_code = 400
    code = "STUDENT_EMAIL_FORMAT_INVALID"
    default_message = "A student e-mail must look like s230205030@ankarabilim.edu.tr (s + 9 digits)."


class AdvisorSelfRegistrationNotAllowed(DomainError):
    status_code = 400
    code = "ADVISOR_SELF_REGISTRATION_NOT_ALLOWED"
    default_message = "Advisor accounts are created by an administrator."


class EmailAlreadyRegistered(DomainError):
    status_code = 409
    code = "EMAIL_ALREADY_REGISTERED"
    default_message = "An account with this e-mail already exists."


class VerificationTokenInvalid(DomainError):
    status_code = 400
    code = "VERIFICATION_TOKEN_INVALID"
    default_message = "The verification link is invalid or has expired."


class EmailAlreadyVerified(DomainError):
    status_code = 409
    code = "EMAIL_ALREADY_VERIFIED"
    default_message = "This e-mail address is already verified."


class EmailNotVerified(DomainError):
    status_code = 403
    code = "EMAIL_NOT_VERIFIED"
    default_message = "You must verify your e-mail address before logging in."


class Unauthorized(DomainError):
    status_code = 401
    code = "UNAUTHORIZED"
    default_message = "Authentication is required."


class Forbidden(DomainError):
    status_code = 403
    code = "FORBIDDEN"
    default_message = "You are not allowed to access this resource."


class TooManyRequests(DomainError):
    status_code = 429
    code = "TOO_MANY_REQUESTS"
    default_message = "Too many attempts. Try again later."


# --- Appointments (#92). Codes follow openapi.yaml (upper-case) ---

class CancellationWindowClosed(DomainError):
    status_code = 409
    code = "CANCELLATION_WINDOW_CLOSED"
    default_message = "An appointment cannot be cancelled within 30 minutes of its start time."
