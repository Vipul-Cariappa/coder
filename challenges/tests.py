import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase

from .models import Question
from .views import question_submit


class QuestionTitleTests(TestCase):
    def setUp(self):
        self.request = RequestFactory().post(
            "/question_submit/",
            {
                "title": "First exercise",
                "difficulty": "EASY",
                "question": "Double a number",
                "start_snippet": "",
                "solution": "example",
                "test_case": "example",
            },
            content_type="application/json",
        )
        self.request.user = User.objects.create(username="student")

    @patch("challenges.views.run_code", return_value={"run": {"code": 0}})
    def test_existing_titles_are_rejected_before_running_code(self, run_code):
        question = Question.objects.create(title="First exercise")
        for verified in (False, True):
            with self.subTest(verified=verified):
                question.question_verified = verified
                question.save()
                response = question_submit(self.request)
                self.assertEqual(response.status_code, 200)
                data = json.loads(response.content)
                self.assertNotEqual(data["code"], 0)
                self.assertEqual(data["stdout"], "")
                self.assertIn("title", data["stderr"])
        run_code.assert_not_called()

    @patch("challenges.views.run_code")
    def test_title_taken_while_code_runs_returns_a_message(self, run_code):
        def reserve_title(*args):
            Question.objects.create(title="First exercise")
            return {"run": {"code": 0}}

        run_code.side_effect = reserve_title
        data = json.loads(question_submit(self.request).content)
        self.assertNotEqual(data["code"], 0)
        self.assertIn("title", data["stderr"])
        self.assertEqual(Question.objects.count(), 1)

    @patch("challenges.views.messages.success")
    @patch("challenges.views.run_code", return_value={"run": {"code": 0}})
    def test_new_title_still_creates_a_question(self, run_code, success):
        response = question_submit(self.request)
        question = Question.objects.get(title="First exercise")
        self.assertEqual(json.loads(response.content), {"pk": question.pk, "code": 0})
        self.assertEqual(question.created_by, self.request.user)
        self.assertFalse(question.question_verified)
        success.assert_called_once()
