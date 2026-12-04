from django.db.models import Q
from django.shortcuts import render

from .models import Device


def dashboard(request):
	return render(
		request,
		'devices/dashboard.html',
		{
			'total_devices': Device.objects.count(),
			'online_count': Device.objects.filter(status=Device.Status.ONLINE).count(),
			'offline_count': Device.objects.filter(status=Device.Status.OFFLINE).count(),
			'location_count': Device.objects.values('location').distinct().count(),
		},
	)


def device_list(request):
	search = request.GET.get('search', '').strip()[:100]
	selected_type = request.GET.get('device_type', '')
	selected_status = request.GET.get('status', '')
	devices = Device.objects.all()

	if search:
		devices = devices.filter(
			Q(device_name__icontains=search)
			| Q(device_id__icontains=search)
			| Q(ip_address__icontains=search)
			| Q(location__icontains=search)
		)
	if selected_type in Device.DeviceType.values:
		devices = devices.filter(device_type=selected_type)
	else:
		selected_type = ''
	if selected_status in Device.Status.values:
		devices = devices.filter(status=selected_status)
	else:
		selected_status = ''

	return render(
		request,
		'devices/device_list.html',
		{
			'devices': devices,
			'search': search,
			'selected_type': selected_type,
			'selected_status': selected_status,
			'device_types': Device.DeviceType.choices,
			'statuses': Device.Status.choices,
			'result_count': devices.count(),
		},
	)
