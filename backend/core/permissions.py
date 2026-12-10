from rest_framework.permissions import BasePermission, SAFE_METHODS

class RolePermission(BasePermission):
    allowed_roles = ()
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and (request.user.is_superuser or request.user.role in self.allowed_roles))

class IsTeacherOrAbove(RolePermission):
    allowed_roles = ('teacher', 'admin', 'super_admin')

class IsAdminRole(RolePermission):
    allowed_roles = ('admin', 'super_admin')

class IsSuperAdmin(RolePermission):
    allowed_roles = ('super_admin',)

class CanManageContent(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated: return False
        if request.method in SAFE_METHODS: return user.is_superuser or user.role in ('student','teacher','admin','super_admin')
        return user.is_superuser or user.role in ('teacher','admin','super_admin')
    def has_object_permission(self, request, view, obj):
        user = request.user
        if request.method in SAFE_METHODS:return user.is_superuser or user.role in ('student','teacher','admin','super_admin')
        if user.is_superuser or user.role in ('admin','super_admin'): return True
        if user.role!='teacher':return False
        owner_id=getattr(obj,'created_by_id',None)
        if owner_id is None:
            course=getattr(obj,'course',None)
            if course is None and hasattr(obj,'module'):course=getattr(obj.module,'course',None)
            if course is None and hasattr(obj,'assessment'):owner_id=getattr(obj.assessment,'created_by_id',None)
            elif course is not None:owner_id=course.created_by_id
        return owner_id==user.id

class IsOwnerOrStaff(BasePermission):
    def has_object_permission(self, request, view, obj):
        user=request.user
        if not user or not user.is_authenticated: return False
        if user.is_superuser or user.role in ('admin','super_admin'): return True
        if user.role == 'teacher':
            group_ids = user.teaching_groups.values_list('students__id', flat=True)
            return getattr(obj,'user_id',None) in group_ids or getattr(obj,'teacher_id',None)==user.id
        return getattr(obj,'user_id',None)==user.id or getattr(obj,'id',None)==user.id
