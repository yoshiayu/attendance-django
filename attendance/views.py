from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.utils import timezone
from django.contrib import messages
from django.db import transaction

from .models import Attendance, LeaveRequest, UserProfile
from .forms import AttendanceForm, LeaveRequestForm

# Tesseract OCR (Install: pip install pytesseract, and install tesseract-ocr binary on OS)
import pytesseract
from PIL import Image

@login_required
def dashboard(request):
    """
    ダッシュボード: 今日の打刻状態と直近の履歴、有給残を表示
    """
    today = timezone.now().date()
    # 今日のデータ取得または作成
    attendance, created = Attendance.objects.get_or_create(user=request.user, date=today)
    
    # 履歴
    history = Attendance.objects.filter(user=request.user).order_by('-date')[:10]
    
    # プロファイル（無ければ作成）
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    context = {
        'attendance': attendance,
        'history': history,
        'profile': profile,
        'today': today,
    }
    return render(request, 'attendance/dashboard.html', context)

class ClockActionView(LoginRequiredMixin, View):
    """
    打刻ボタン処理
    """
    def post(self, request, action):
        today = timezone.now().date()
        attendance, _ = Attendance.objects.get_or_create(user=request.user, date=today)
        now = timezone.now()

        if action == 'clock_in':
            if not attendance.clock_in:
                attendance.clock_in = now
                messages.success(request, 'おはようございます。出勤しました。')
        elif action == 'clock_out':
            attendance.clock_out = now
            # ここで計算ロジックを実行
            # 注意: 実際にはトランザクションとプロファイルの更新を厳密に行う必要があります
            with transaction.atomic():
                attendance.calculate_daily_status()
                # プロファイルの有給残高を減算
                profile = request.user.profile
                if attendance.deducted_paid_leave > 0:
                    profile.paid_leave_hours_remaining -= attendance.deducted_paid_leave
                    # 0未満にならないようには calculate_daily_status で制御済みだが念のため
                    if profile.paid_leave_hours_remaining < 0:
                         profile.paid_leave_hours_remaining = 0
                    profile.save()
            messages.success(request, 'お疲れ様でした。退勤しました。')
        elif action == 'break_start':
            attendance.break_start = now
            messages.info(request, '休憩に入ります。')
        elif action == 'break_end':
            attendance.break_end = now
            messages.info(request, '休憩を終了しました。')
        elif action == 'outing_start':
            attendance.outing_start = now
            messages.info(request, '中抜けを開始します。有給残高から充当されます。')
        elif action == 'outing_end':
            attendance.outing_end = now
            messages.info(request, '中抜けから戻りました。')
        
        attendance.save()
        return redirect('dashboard')

@login_required
def request_list(request):
    """申請一覧と新規作成"""
    requests = LeaveRequest.objects.filter(user=request.user).order_by('-date')
    
    if request.method == 'POST':
        form = LeaveRequestForm(request.POST, request.FILES)
        if form.is_valid():
            leave_request = form.save(commit=False)
            leave_request.user = request.user
            
            # OCR処理（簡易実装）
            if leave_request.attachment:
                try:
                    # Windows等でパスが通っていない場合は pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe' が必要
                    img = Image.open(leave_request.attachment)
                    text = pytesseract.image_to_string(img, lang='eng+jpn') # 日本語対応前提
                    leave_request.ocr_text = text
                except Exception as e:
                    leave_request.ocr_text = f"OCR Error: {str(e)}"
            
            leave_request.save()
            messages.success(request, '申請を送信しました。')
            return redirect('request_list')
    else:
        form = LeaveRequestForm()

    return render(request, 'attendance/request_form.html', {'requests': requests, 'form': form})
