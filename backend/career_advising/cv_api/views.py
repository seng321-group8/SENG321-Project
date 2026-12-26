"""CV endpoints (#168). Students manage their own CV; the assigned advisor can download it."""
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..accounts.permissions import IsAdvisor, IsStudent
from . import services


class MyCvView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]
    parser_classes = [MultiPartParser]

    def put(self, request):
        """PUT /students/me/cv  (uploadMyCv)"""
        return Response(services.upload_cv(request.user, request.FILES.get("file")))

    def get(self, request):
        """GET /students/me/cv  (downloadMyCv)"""
        return services.download_my_cv(request.user)

    def delete(self, request):
        """DELETE /students/me/cv  (deleteMyCv)"""
        services.delete_my_cv(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class StudentCvView(APIView):
    permission_classes = [IsAuthenticated, IsAdvisor]

    def get(self, request, student_id):
        """GET /students/{studentId}/cv  (downloadStudentCv)"""
        return services.download_student_cv(request.user, student_id)
