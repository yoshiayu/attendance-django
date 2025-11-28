from django import forms
from .models import Attendance, LeaveRequest

class AttendanceForm(forms.ModelForm):
    class Meta:
        model = Attendance
        fields = ['clock_in', 'clock_out', 'break_start', 'break_end', 'outing_start', 'outing_end', 'note']
        widgets = {
            'clock_in': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'clock_out': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'break_start': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'break_end': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'outing_start': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'outing_end': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'note': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class LeaveRequestForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ['date', 'request_type', 'reason', 'attachment']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'request_type': forms.Select(attrs={'class': 'form-select'}),
            'reason': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'attachment': forms.FileInput(attrs={'class': 'form-control'}),
        }
