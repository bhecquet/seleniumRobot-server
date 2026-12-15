'''
Created on 11 mai 2020

@author: S047432
'''
from django.contrib.auth.mixins import AccessMixin
from seleniumRobotServer.permissions.permissions import APP_SPECIFIC_RESULT_VIEW_PERMISSION_PREFIX, \
    ENV_SPECIFIC_RESULT_VIEW_PERMISSION_PREFIX


class LoginRequiredMixinConditional(AccessMixin):
    """
    Require authentication and permission on the target application or environment.
    Missing targets do not grant access.
    """
    
    def get_target_application(self):
        """
        Method that returns the application object related to what user wants to view
        
        """
        raise NotImplementedError("get_target_application must be overridden")

    def get_target_environment(self):
        """
        Method that returns the environment object related to what user wants to view

        """
        raise NotImplementedError("get_target_environment must be overridden")
    
    def _get_target_application(self):
        try:
            return self.get_target_application()
        except Exception as e:
            return None

    def _get_target_environment(self):
        try:
            return self.get_target_environment()
        except Exception as e:
            return None

    def dispatch(self, request, *args, **kwargs):
        
        # No permission if not authenticated
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        
        # Require permission on at least one target.
        if not self._has_application_permission(self._get_target_application()) and not self._has_environment_permission(self._get_target_environment()):
            return self.handle_no_permission()

        return super().dispatch(request, *args, **kwargs)
    
    def _has_application_permission(self, application):
        """
        Return True only if the target application exists and the user has permission.
        """
        if application:
            return self.request.user.has_perm(APP_SPECIFIC_RESULT_VIEW_PERMISSION_PREFIX + application.name)
        
        else:
            return False

    def _has_environment_permission(self, environment):
        """
        Return True only if the target environment exists and the user has permission.
        """
        if environment:
            return self.request.user.has_perm(ENV_SPECIFIC_RESULT_VIEW_PERMISSION_PREFIX + environment.name)

        else:
            return False
      