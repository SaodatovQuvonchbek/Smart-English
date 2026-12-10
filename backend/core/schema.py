from drf_spectacular.extensions import OpenApiAuthenticationExtension

class DeviceBoundJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class='core.authentication.DeviceBoundJWTAuthentication'
    name='bearerAuth'
    def get_security_definition(self,auto_schema):
        return {'type':'http','scheme':'bearer','bearerFormat':'JWT'}
