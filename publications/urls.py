from django.urls import path
from django.contrib.auth import views as auth
from . import views
from .forms import LoginForm
urlpatterns=[
path('',views.home,name='home'),path('publications/',views.catalog,name='catalog'),path('publications/<int:pk>/',views.detail,name='detail'),path('publications/<int:pk>/download/',views.download,name='download'),
path('login/',auth.LoginView.as_view(template_name='login.html',authentication_form=LoginForm,redirect_authenticated_user=True),name='login'),path('logout/',auth.LogoutView.as_view(),name='logout'),path('signup/',views.signup,name='signup'),path('activation/sent/',views.activation_sent,name='activation_sent'),path('activation/resend/',views.resend,name='resend'),path('activation/<uidb64>/<token>/',views.activate,name='activate'),
path('cabinet/',views.dashboard,name='dashboard'),path('cabinet/add/',views.publication_create,name='publication_create'),path('cabinet/<int:pk>/edit/',views.publication_edit,name='publication_edit'),path('cabinet/<int:pk>/delete/',views.publication_delete,name='publication_delete'),
path('news/',views.news,name='news'),path('news/<int:pk>/',views.news_detail,name='news_detail'),path('feedback/',views.feedback,name='feedback'),path('chat/',views.chat,name='chat'),path('chat/feed/',views.chat_feed,name='chat_feed'),path('chat/<int:pk>/',views.chat,name='chat_thread'),path('chat/<int:pk>/feed/',views.chat_feed,name='chat_feed_thread'),
path('password/reset/',auth.PasswordResetView.as_view(),name='password_reset'),path('password/reset/done/',auth.PasswordResetDoneView.as_view(),name='password_reset_done'),path('password/reset/<uidb64>/<token>/',auth.PasswordResetConfirmView.as_view(),name='password_reset_confirm'),path('password/reset/complete/',auth.PasswordResetCompleteView.as_view(),name='password_reset_complete'),]
