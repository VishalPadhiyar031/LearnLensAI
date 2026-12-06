from django.urls import path
from . import views

urlpatterns = [
    path('', views.upload_file, name='upload'),
    path('files/', views.file_list,name='file_list'),
    path('files/<int:id>/', views.file_detail, name='file_detail'),
    path('files/<int:id>/chat/', views.file_chat, name='file_chat'),
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path('files/<int:id>/regenerate/', views.regenerate_summary, name='regenerate'),
    path('files/<int:file_id>/submit-quiz/', views.submit_quiz, name='submit_quiz'),
    path('forgot_password/', views.forgot_password, name='forgot_password'),
    path('verify_otp/', views.verify_otp, name='verify_otp'),
    path('reset_password/', views.reset_password_otp, name='reset_password_otp'),
    path('admin-login/', views.admin_login, name='admin_login'),
]