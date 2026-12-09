from rest_framework.throttling import AnonRateThrottle


class PublicEnquiryThrottle(AnonRateThrottle):
    scope = "public_enquiry"


class PublicGuestRequestThrottle(AnonRateThrottle):
    scope = "public_guest_request"
