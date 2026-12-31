from django import forms

from .models import Answer, Question, AnswerComments, QuestionComments


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = (
            "title",
            "question",
            "difficulty",
            "start_snippet",
            "solution",
            "test_case",
        )

        help_texts = {
            "title": "Choose a unique title. Titles awaiting verification are also reserved.",
            "question": "Describe the question. Provide some examples for specific inputs",
            "start_snippet": "Add a starting code block to help the user start to solve the question",
            "solution": "Provide your solution for our system to verify",
            "test_case": "Provide test cases to check against if the given solution is correct",
        }


class AnswerForm(forms.ModelForm):
    class Meta:
        model = Answer
        fields = ("answer",)


class QuestionCommentForm(forms.ModelForm):
    class Meta:
        model = QuestionComments
        fields = ("message",)


class AnswerCommentForm(forms.ModelForm):
    class Meta:
        model = AnswerComments
        fields = ("message",)
