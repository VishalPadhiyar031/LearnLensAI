from django.shortcuts import render, redirect, get_object_or_404
from.models import UploadedFile
from .utils import extract_text_from_file, generate_summary, generate_quiz_from_summary, get_flashcards_from_ai, get_keypoints_from_ai ,get_chat_reply_from_ai
import os
import re
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
import random
from django.core.mail import send_mail
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from .models import PasswordOTP
from django.contrib import messages

@login_required
def upload_file(request):
    if request.method == 'POST':
        title = request.POST.get('title')
        file = request.FILES.get('file')

        if file:
            ext = os.path.splitext(file.name)[1].lower().replace('.', '', 1)
            file_type = ext

            if file_type in ['jpg', 'jpeg', 'png']:
                file_type = 'image'
            if file_type == 'doc':
                file_type = 'docx'
            if file_type == 'ppt':
                file_type = 'pptx'

            obj = UploadedFile.objects.create(
                user=request.user,
                title=title if title else file.name,
                file=file,
                file_type=file_type
            )

            # AI Processing
            try:
                text = extract_text_from_file(obj.file.path, obj.file_type)
                obj.extracted_text = text
                obj.summary = generate_summary(text)
                obj.save()
            except Exception as e:
                print(f"Error: {e}")
                obj.summary = f"Error: {e}"
                obj.save()

            return redirect('file_detail', id=obj.id)

    return render(request, 'core/upload.html')


@login_required
def file_list(request):
    files = UploadedFile.objects.filter(user=request.user).order_by('-id')
    return render(request, 'core/file_list.html', {'files': files})

@login_required
def file_detail(request, id):
    file = get_object_or_404(UploadedFile, id=id, user=request.user)
    tab = request.GET.get('tab', 'summary')
    tab_lower = tab.lower()

    if tab == 'summary' and not file.summary_viewed:
        file.summary_viewed = True
        file.save()
    if tab == 'flashcards' and not file.flashcards_viewed:
        file.flashcards_viewed = True
        file.save()
    progress = 0
    if file.summary_viewed:
        progress += 30
    if file.flashcards_viewed:
        progress += 30
        progress += int((file.quiz_score or 0) / 10 * 40)

    
    

    quiz_json = "[]"
    if file.quiz_data:
        quiz_json = json.dumps(file.quiz_data)
    
    # FIX: Summary chahe kaise bhi ho, quiz banao - quiz tab pe ya file me quiz_data na ho tab
    if tab == 'quiz' or not file.quiz_data:
        # Agar summary hai to summary se, nahi to original text se
        content_for_quiz = file.summary if file.summary and len(file.summary) > 100 else file.extracted_text
        
        if content_for_quiz and len(content_for_quiz) > 50 and "There is very little text" not in content_for_quiz:
            try:
                print("Generating quiz from content...")
                from .ai_service import generate_quiz_from_summary
                quiz_data = generate_quiz_from_summary(content_for_quiz[:8000]) # 8000 char limit
                if quiz_data and len(quiz_data) > 0:
                    file.quiz_data = quiz_data
                    file.save()
                    quiz_json = json.dumps(quiz_data)
                    print("QUIZ DATA:", quiz_data)
                    print("QUIZ SAMPLE:", quiz_data[:1])
                    print("QUIZ JSON:", quiz_json)
                    print("Quiz saved!")
            except Exception as e:
                print("Quiz gen error:", e)
                # quiz_json [] hi rahega, frontend dummy nahi dikhayega ab
                quiz_json = json.dumps([])
    if tab == 'flashcards':
        print(">> Flashcards tab clicked, data:", file.flashcards_data)
        if not file.flashcards_data:
            print(">> Generating flashcards now...")
            txt = extract_text_from_file(file.file.path)
            cards = get_flashcards_from_ai(txt)
            print(">> FLASHCARDS GENERATED:", len(cards))
            file.flashcards_data = cards
            file.save()
            print(">> Flashcards saved!")

    if tab_lower == 'keypoints':
        print(f">> Keypoints tab clicked, data: {file.key_points_data}")
        if not file.key_points_data:
            print(">> Generating keypoints now...")
            txt = extract_text_from_file(file.file.path)
            print(f"Extracting: {file.file.path} | text len: {len(txt)}")
            points = get_keypoints_from_ai(txt)
            file.key_points_data = points
            file.save()
            print(f">> KEYPOINTS GENERATED: {len(points)}")
            print(">> Keypoints saved!")

    # --- CHAT TAB ---
    if tab_lower == 'chatbot':
        print(">> Chat tab clicked")
        # Chat me pehle se kuch generate nahi karna
        # User jab message bhejega tab file_chat() chalega
        pass

    return render(request, 'core/file_detail.html', {
        'file': file,
        'tab': tab,
        'quiz_json': quiz_json,

    
    })



# --- CHAT API - ALAG SE, TAB KE BAHAR ---
@csrf_exempt
def file_chat(request, id):
    if request.method != "POST":
        return JsonResponse({"error": "Only POST allowed"}, status=405)
    try:
        data = json.loads(request.body)
        user_msg = data.get("message", "").strip()
        if not user_msg:
            return JsonResponse({"error": "Empty message"}, status=400)

        file = get_object_or_404(UploadedFile, id=id, user=request.user)
        txt = extract_text_from_file(file.file.path)
        reply = get_chat_reply_from_ai(txt, user_msg)
        return JsonResponse({"reply": reply})

    except Exception as e:
        print("CHAT ERROR:", e)
        return JsonResponse({"error": str(e)}, status=500)


@login_required
@csrf_exempt
def submit_quiz(request, file_id):
    import json
    from django.http import JsonResponse
    data = json.loads(request.body)
    score = data.get('score', 0)
    file = UploadedFile.objects.get(id=file_id)

    # 1. Quiz Score save karo - purane se bada ho toh hi
    if score > (file.quiz_score or 0):
        file.quiz_score = score

    # 2. 👇 YE MISSING THA - Progress dobara calculate karo
    progress = 0
    if file.summary_viewed:
        progress += 30
    if file.flashcards_viewed:
        progress += 30
    # Quiz ka 40% - 10 me se jitne sahi, utna
    progress += int((file.quiz_score / 10) * 40)
    file.save()

    return JsonResponse({'ok': True, 'quiz_score': file.quiz_score, 'progress_percent': progress})

@login_required
def regenerate_summary(request, id):
    file = get_object_or_404(UploadedFile, id=id, user=request.user)
    try:
        text = extract_text_from_file(file.file.path, file.file_type)
        if not text:
            text = file.extracted_text or ""
        file.extracted_text = text
        file.summary = generate_summary(text)
        file.save()
    except Exception as e:
        print(f"REGENERATE ERROR: {e}")
        file.summary = f"Regenerate failed: {e}"
        file.save()
    # Ye return function ka hai, try/except ke bahar
    return redirect('file_detail', id=file.id)


# ------------ LOGIN ------------
def login_view(request):
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()
        password = request.POST.get('password') or ''
        remember = request.POST.get('remember')

        # 1. Empty check
        if not email or not password:
            return render(request, 'core/login.html', {'error': 'Please enter both email and password.'})

        # 2. Email format check
        if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", email):
            return render(request, 'core/login.html', {'error': 'Please enter a valid email address.'})

        # 3. Password length check
        if len(password) < 8:
            return render(request, 'core/login.html', {'error': 'Password must be at least 8 characters long.'})

        try:
            user_obj = User.objects.get(email=email)
            user = authenticate(request, username=user_obj.username, password=password)
        except User.DoesNotExist:
            user = None

        if user is not None:
            login(request, user)
            if not remember:
                request.session.set_expiry(0)  # browser band -> logout
            return redirect('file_list')  # login ke baad files page pe
        else:
            return render(request, 'core/login.html', {'error': 'Email or password is wrong.'})

    return render(request, 'core/login.html')

# ---------- SIGNUP ----------
def signup_view(request):
    if request.method == 'POST':
        full_name = (request.POST.get('full_name') or '').strip()
        email = (request.POST.get('email') or '').strip().lower()
        password = request.POST.get('password') or ''
        confirm = request.POST.get('confirm_password') or ''

        # 1. Empty check - Sab kuch bharna zaroori hai
        if not full_name or not email or not password or not confirm:
            return render(request, 'core/signup.html', {'error': 'All fields are required.'})

        # 2. Full Name validation
        if len(full_name) < 3:
            return render(request, 'core/signup.html', {'error': 'Full name must be at least 3 characters long.'})
        if not re.match(r"^[A-Za-z ]+$", full_name):
            return render(request, 'core/signup.html', {'error': 'Full name must contain only letters and spaces.'})

        # 3. Email format validation
        if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", email):
            return render(request, 'core/signup.html', {'error': 'Please enter a valid email address.'})

        # 4. Password Match
        if password != confirm:
            return render(request, 'core/signup.html', {'error': 'Passwords do not match.'})

        # 5. Password Strong validation
        if len(password) < 8:
            return render(request, 'core/signup.html', {'error': 'Password must be at least 8 characters long.'})
        if not re.search(r"[A-Z]", password):
            return render(request, 'core/signup.html', {'error': 'Password must contain at least 1 uppercase letter (A-Z).'})
        if not re.search(r"[a-z]", password):
            return render(request, 'core/signup.html', {'error': 'Password must contain at least 1 lowercase letter (a-z).'})
        if not re.search(r"[0-9]", password):
            return render(request, 'core/signup.html', {'error': 'Password must contain at least 1 number (0-9).'})
        if not re.search(r"[!@#$%^&*]", password):
            return render(request, 'core/signup.html', {'error': 'Password must contain at least 1 special character (!@#$).'})

        # 6. Email pehle se hai ya nahi
        if User.objects.filter(email=email).exists():
            return render(request, 'core/signup.html', {'error': 'This email already exists. Please login.'})

        # 7. Full Name ko first name save karna
        first = full_name
        # 8. User banao - PostgreSQL me jayega
        User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=first,
        )
        return redirect('login')

    return render(request, 'core/signup.html')
# ---------- LOGOUT ----------
def logout_view(request):
    logout(request)
    return redirect('login')



# STEP 1 - Email daalo, OTP bhejo
def forgot_password(request):
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()

        # 1. Empty check
        if not email:
            return render(request, 'core/forgot_password.html', {'error': 'Please enter your email address.'})

        # 2. Email format check
        if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", email):
            return render(request, 'core/forgot_password.html', {'error': 'Please enter a valid email address.'})

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return render(request, 'core/forgot_password.html', {'error': 'This email is not registered.'})

        # Purana OTP delete karke naya banao
        PasswordOTP.objects.filter(user=user).delete()
        otp_code = str(random.randint(100000, 999999))
        PasswordOTP.objects.create(user=user, otp=otp_code)

        # Email bhejo - Abhi Terminal me dikhega
        send_mail(
            'Password Reset OTP',
            f'Your OTP is: {otp_code}. It will expire in 5 minutes.',
            'noreply@teriproject.com',
            [email],
            fail_silently=False,
        )
        request.session['reset_email'] = email
        return redirect('verify_otp')
    return render(request, 'core/forgot_password.html')

# STEP 2 - OTP verify karo
def verify_otp(request):
    email = request.session.get('reset_email')
    if not email:
        return redirect('forgot_password')

    if request.method == 'POST':
        entered_otp = (request.POST.get('otp') or '').strip()

        # 1. Empty check
        if not entered_otp:
            return render(request, 'core/verify_otp.html', {'error': 'Please enter the OTP.'})

        # 2. OTP must be 6 digit number
        if not entered_otp.isdigit() or len(entered_otp) != 6:
            return render(request, 'core/verify_otp.html', {'error': 'OTP must be 6 digits.'})

        try:
            otp_obj = PasswordOTP.objects.get(user__email=email, otp=entered_otp, is_used=False)
            if otp_obj.is_expired():
                return render(request, 'core/verify_otp.html', {'error': 'OTP has expired! Please request a new one.'})

            otp_obj.is_used = True
            otp_obj.save()
            request.session['otp_verified'] = True
            return redirect('reset_password_otp')
        except PasswordOTP.DoesNotExist:
            return render(request, 'core/verify_otp.html', {'error': 'Incorrect OTP! Please try again.'})

    return render(request, 'core/verify_otp.html')

# STEP 3 - Naya password set karo
def reset_password_otp(request):
    if not request.session.get('otp_verified'):
        return redirect('forgot_password')

    if request.method == 'POST':
        pass1 = request.POST.get('new_password') or ''
        pass2 = request.POST.get('confirm_password') or ''

        # 1. Empty check
        if not pass1 or not pass2:
            return render(request, 'core/reset_password_otp.html', {'error': 'Password cannot be empty.'})

        # 2. Match check
        if pass1 != pass2:
            return render(request, 'core/reset_password_otp.html', {'error': 'Both passwords do not match.'})

        # 3. Strong Password - Same as Signup wala
        if len(pass1) < 8:
            return render(request, 'core/reset_password_otp.html', {'error': 'Password must be at least 8 characters long.'})
        if not re.search(r"[A-Z]", pass1):
            return render(request, 'core/reset_password_otp.html', {'error': 'Password must contain at least 1 uppercase letter (A-Z).'})
        if not re.search(r"[a-z]", pass1):
            return render(request, 'core/reset_password_otp.html', {'error': 'Password must contain at least 1 lowercase letter (a-z).'})
        if not re.search(r"[0-9]", pass1):
            return render(request, 'core/reset_password_otp.html', {'error': 'Password must contain at least 1 number (0-9).'})
        if not re.search(r"[!@#$%^&*]", pass1):
            return render(request, 'core/reset_password_otp.html', {'error': 'Password must contain at least 1 special character (!@#$).'})

        email = request.session.get('reset_email')
        if not email:
            return redirect('forgot_password')

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return redirect('forgot_password')

        # 4. Purana wala password dobara mat rakhne de
        if user.check_password(pass1):
            return render(request, 'core/reset_password_otp.html', {'error': 'New password must be different from old password.'})

        user.set_password(pass1)
        user.save()

        messages.success(request, 'Password updated successfully! Please login with your new password.')
        del request.session['reset_email']
        del request.session['otp_verified']
        return redirect('login')

    return render(request, 'core/reset_password_otp.html')


def admin_login(request):
    error = None
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        try:
            user_obj = User.objects.get(email=email)
            user = authenticate(request, username=user_obj.username, password=password)
        except User.DoesNotExist:
            user = None

        # Sirf Admin ko hi andar jane denge
        if user is not None and (user.is_staff or user.is_superuser):
            login(request, user)
            return redirect('/admin/')  # Admin ke andar bhej denge
        else:
            error = "Only Admin can login here!"

    return render(request, 'admin/Admin_login.html', {'error': error})