from django.urls import path

from . import views

app_name = "alerts"

urlpatterns = [
    path("", views.index, name="index"),
    path("api/alert/", views.api_alert, name="api_alert"),
    path("api/report/", views.api_report, name="api_report"),
    path("api/safe/", views.api_safe, name="api_safe"),
    path("api/subscribe/", views.api_subscribe, name="api_subscribe"),
    path("sensor/", views.sensor_page, name="sensor"),
    path("check/", views.check_page, name="check"),
    path("qr/<slug:target>.svg", views.qr_svg, name="qr"),
    path("poster/", views.poster, name="poster"),
    path("live/", views.live_map, name="live"),
    path("api/live/", views.api_live, name="api_live"),
    path("api/check/", views.api_check, name="api_check"),
    path("demo/", views.presentation, name="presentation"),
    path("api/sensor/ping/", views.api_sensor_ping, name="api_sensor_ping"),
    path("api/sensor/shake/", views.api_sensor_shake, name="api_sensor_shake"),
    path("api/sensor/safe/", views.api_sensor_safe, name="api_sensor_safe"),
    path("api/sensors/live/", views.api_sensors_live, name="api_sensors_live"),
    path("api/demo/quake/", views.api_demo_quake, name="api_demo_quake"),
    path("api/demo/reset/", views.api_demo_reset, name="api_demo_reset"),
]
