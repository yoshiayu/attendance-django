from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta, datetime
import math

class UserProfile(models.Model):
    """
    ユーザーの拡張情報
    有給休暇残時間を管理（20日 * 8時間 = 160時間）
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    # 分単位で管理するか時間単位かによりますが、計算しやすいようにFloatまたは分単位Integer推奨。ここでは時間(Float)。
    paid_leave_hours_remaining = models.FloatField(default=160.0, verbose_name="有給残時間")

    def __str__(self):
        return f"{self.user.username} - 残: {self.paid_leave_hours_remaining}h"

class Attendance(models.Model):
    """
    日次勤怠データ
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.now, verbose_name="日付")
    
    # 打刻情報
    clock_in = models.DateTimeField(null=True, blank=True, verbose_name="出勤時間")
    clock_out = models.DateTimeField(null=True, blank=True, verbose_name="退勤時間")
    
    break_start = models.DateTimeField(null=True, blank=True, verbose_name="休憩開始")
    break_end = models.DateTimeField(null=True, blank=True, verbose_name="休憩終了")
    
    # 中抜け（私用外出）
    outing_start = models.DateTimeField(null=True, blank=True, verbose_name="中抜け開始")
    outing_end = models.DateTimeField(null=True, blank=True, verbose_name="中抜け終了")

    # 計算結果保持用
    overtime_hours = models.FloatField(default=0.0, verbose_name="残業時間")
    deducted_paid_leave = models.FloatField(default=0.0, verbose_name="充当した有給時間")
    
    note = models.TextField(blank=True, null=True, verbose_name="備考")

    class Meta:
        unique_together = ('user', 'date')
        ordering = ['-date']

    def work_duration(self):
        """実働時間の計算"""
        if not (self.clock_in and self.clock_out):
            return 0.0
        
        # 基本労働時間
        total = (self.clock_out - self.clock_in).total_seconds()
        
        # 休憩控除
        if self.break_start and self.break_end:
            total -= (self.break_end - self.break_start).total_seconds()
            
        # 中抜け時間（純粋な外出時間）
        outing_seconds = 0
        if self.outing_start and self.outing_end:
            outing_seconds = (self.outing_end - self.outing_start).total_seconds()
            # ここでは実働から引く（給与計算上は働いていないため）
            total -= outing_seconds
            
        return max(0, total / 3600.0) # 時間換算

    def calculate_daily_status(self):
        """
        保存時に呼び出す計算ロジック
        中抜け時間を有給残高から充当し、残業時間を計算する
        """
        # 基準労働時間（例: 8時間）
        STANDARD_WORK_HOURS = 8.0
        
        if not (self.clock_in and self.clock_out):
            return

        # 1. 中抜け時間の算出
        outing_hours = 0.0
        if self.outing_start and self.outing_end:
            outing_duration = (self.outing_end - self.outing_start).total_seconds()
            outing_hours = outing_duration / 3600.0

        # 2. 有給充当ロジック
        # 既に充当済みでなければ計算（再保存時の二重減算防止ロジックが必要だが、今回は簡易実装）
        # ※本来はTransaction内で処理すべき
        profile = self.user.profile
        
        # 今回充当する時間
        amount_to_deduct = 0.0
        
        if outing_hours > 0:
            if profile.paid_leave_hours_remaining >= outing_hours:
                amount_to_deduct = outing_hours
            else:
                amount_to_deduct = profile.paid_leave_hours_remaining
            
            # ここでUserProfileを更新するのはsaveメソッド内で行うと副作用が強いため
            # View側で確定時に呼ぶのが安全だが、要件のロジックとしてここに記述
            # 実際には self.deducted_paid_leave に記録し、ViewでProfileを更新するフローを推奨
        
        self.deducted_paid_leave = amount_to_deduct

        # 3. 残業時間の計算
        # 実働時間
        actual_work = self.work_duration()
        
        # 「中抜けを有給で埋めた」場合、その分は労働時間とみなして残業計算のベースに加えるか？
        # 一般的には「実働 + 有給充当」が所定を超えたら残業
        effective_work_time = actual_work + self.deducted_paid_leave
        
        if effective_work_time > STANDARD_WORK_HOURS:
            self.overtime_hours = effective_work_time - STANDARD_WORK_HOURS
        else:
            # 160時間が無くなって相殺する場合
            # 実働が足りておらず、かつ有給も充当しきれなかった場合、残業時間から引く（マイナス残業＝欠勤控除）
            shortage = STANDARD_WORK_HOURS - effective_work_time
            self.overtime_hours = -shortage

    def __str__(self):
        return f"{self.date} - {self.user.username}"


class LeaveRequest(models.Model):
    """
    各種申請
    """
    REQUEST_TYPES = (
        ('PAID', '有給休暇'),
        ('OVERTIME', '残業申請'),
        ('SPECIAL', '特別休暇'),
        ('SICK', '病気休暇'),
        ('MATERNITY', '産休・育休'),
    )
    STATUS_CHOICES = (
        ('PENDING', '承認待ち'),
        ('APPROVED', '承認'),
        ('REJECTED', '却下'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.now, verbose_name="対象日")
    request_type = models.CharField(max_length=20, choices=REQUEST_TYPES, verbose_name="申請種別")
    reason = models.TextField(verbose_name="理由")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', verbose_name="状態")
    
    # OCR解析用の画像添付
    attachment = models.ImageField(upload_to='receipts/', blank=True, null=True, verbose_name="添付画像(OCR)")
    ocr_text = models.TextField(blank=True, null=True, verbose_name="OCR解析結果")

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_request_type_display()} - {self.user.username}"
