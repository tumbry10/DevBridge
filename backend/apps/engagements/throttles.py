from rest_framework.throttling import AnonRateThrottle


class PublicEnquiryThrottle(AnonRateThrottle):
    scope = "public_enquiry"

