import re
from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.db import transaction
from .models import Branch, Faculty, Department, Profile, Publication, Feedback, ChatMessage

def clean_name(value):
    value=value.strip()
    if value and not all(c.isalpha() or c in " -’'" for c in value):
        raise forms.ValidationError('Допустимы буквы, пробелы, дефис и апостроф.')
    return value

class FacultySelect(forms.Select):
    def create_option(self, name, value, *args, **kwargs):
        option = super().create_option(name, value, *args, **kwargs)
        if hasattr(value, 'instance'):
            option['attrs']['data-branch'] = value.instance.branch
        return option


class DepartmentSelect(forms.Select):
    def create_option(self, name, value, *args, **kwargs):
        option = super().create_option(name, value, *args, **kwargs)
        if hasattr(value, 'instance'):
            option['attrs']['data-faculty'] = value.instance.faculty_id
        return option


class SignupForm(UserCreationForm):
    last_name=forms.CharField(label='Фамилия',max_length=100)
    first_name=forms.CharField(label='Имя',max_length=100)
    patronymic=forms.CharField(label='Отчество',max_length=100,required=False)
    branch = forms.ChoiceField(label='Филиал')
    faculty=forms.ModelChoiceField(widget=FacultySelect,label='Факультет', queryset=Faculty.objects.all(), empty_label='Выберите факультет')
    department=forms.ModelChoiceField(label='Кафедра',widget=DepartmentSelect,queryset=Department.objects.all(),empty_label='Выберите кафедру')
    email=forms.EmailField(label='Электронная почта',max_length=254)
    class Meta:
        model=User
        fields=('last_name','first_name','patronymic','branch','faculty','department','username','email','password1','password2')
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        available = set(Department.objects.values_list('faculty__branch', flat=True))
        self.fields['branch'].choices = [('', 'Выберите филиал')] + [
            (key, label) for key, label in Branch.choices if key in available]
        self.fields['username'].label='Логин'
        self.fields['password2'].label='Повторите пароль'
        for name,field in self.fields.items():
            if not isinstance(field.widget,forms.Select): field.widget.attrs['placeholder']={'last_name':'Введите фамилию','first_name':'Введите имя','patronymic':'Введите отчество','username':'Введите логин','email':'Введите электронную почту','password1':'Введите пароль','password2':'Повторите пароль'}.get(name,'')
    def clean_faculty(self):
        faculty = self.cleaned_data['faculty']
        if faculty.branch != self.cleaned_data.get('branch'):
            raise forms.ValidationError('Выберите факультет указанного филиала.')
        return faculty

    def clean_department(self):
        department = self.cleaned_data['department']
        faculty = self.cleaned_data.get('faculty')
        if faculty and department.faculty_id != faculty.pk:
            raise forms.ValidationError('Выберите кафедру указанного факультета.')
        return department

    def clean_last_name(self): return clean_name(self.cleaned_data['last_name'])
    def clean_first_name(self): return clean_name(self.cleaned_data['first_name'])
    def clean_patronymic(self): return clean_name(self.cleaned_data['patronymic'])
    def clean_email(self):
        email=self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists(): raise forms.ValidationError('Этот адрес уже зарегистрирован.')
        return email
    @transaction.atomic
    def save(self,commit=True):
        user=super().save(commit=False)
        user.is_active=False
        if commit:
            user.save()
            Profile.objects.create(user=user,patronymic=self.cleaned_data['patronymic'],department=self.cleaned_data['department'])
        return user

class LoginForm(AuthenticationForm):
    username=forms.CharField(label='Логин',widget=forms.TextInput(attrs={'placeholder':'Введите логин...','autocomplete':'username'}))
    password=forms.CharField(label='Пароль',widget=forms.PasswordInput(attrs={'placeholder':'Введите пароль...','autocomplete':'current-password'}))

class PublicationForm(forms.ModelForm):
    class Meta:
        model=Publication
        fields=['title','kind','vak','rinc','journal','year','coauthors','abstract','file']
        widgets={'abstract':forms.Textarea(attrs={'rows':4}),'file':forms.FileInput(attrs={'accept':'.pdf,.doc,.docx,.xls,.xlsx,.odt'})}
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['abstract'].required = True
        self.fields['file'].required = not self.instance.source

    def clean_year(self):
        from .models import current_year
        year=self.cleaned_data['year']
        if year>current_year(): raise forms.ValidationError('Год не может быть больше текущего.')
        return year

class FeedbackForm(forms.ModelForm):
    class Meta:
        model=Feedback
        fields=['name','email','subject','body']
        widgets={'body':forms.Textarea(attrs={'rows':5})}

class ChatForm(forms.ModelForm):
    class Meta:
        model=ChatMessage
        fields=['body']
        widgets={'body':forms.Textarea(attrs={'rows':2,'placeholder':'Введите сообщение...'})}

class ResendForm(forms.Form):
    email=forms.EmailField(label='Электронная почта')
