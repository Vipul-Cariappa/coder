import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import AnswerForm, QuestionForm, AnswerCommentForm, QuestionCommentForm
from .functions import markdown, prepare_test_case, run_code
from .models import Answer, Question, AnswerComments, QuestionComments


# Create your views here.
@login_required
def question_submit(request):
    active_user = request.user

    if request.method == "POST":
        post = json.loads(request.body.decode("utf-8"))

        title = post["title"]
        duplicate_title = {
            "code": 1,
            "stdout": "",
            "stderr": "This title is already in use. Please choose another title.",
        }
        if Question.objects.filter(title=title).exists():
            return JsonResponse(duplicate_title)

        test_case = prepare_test_case(post["test_case"])
        solution = post["solution"]

        code_run_result = run_code(solution, test_case)["run"]

        if code_run_result["code"] == 0:
            # Another submission may have taken the title while the code ran.
            question, created = Question.objects.get_or_create(
                title=title,
                defaults={
                    "question": post["question"],
                    "questionHTML": markdown(post["question"]),
                    "solution": solution,
                    "test_case": post["test_case"],
                    "start_snippet": post["start_snippet"],
                    "created_by": active_user,
                    "difficulty": post["difficulty"],
                },
            )
            if not created:
                return JsonResponse(duplicate_title)

            messages.success(request, "Question Added Successfully")
            return JsonResponse({"pk": question.pk, "code": 0})

        else:
            return JsonResponse(code_run_result)

    form = QuestionForm()
    return render(request, "challenge/question_submit.html", {"form": form})


def questions_list(request, difficulty=None):
    questions = Question.objects.filter(question_verified=True).order_by("-upload_time")
    if not (difficulty is None):
        try:
            questions = questions.filter(difficulty=difficulty)
        except:
            pass

    paginator = Paginator(questions, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {"page_obj": page_obj, "page_range": paginator.page_range}

    return render(request, "challenge/questions_list.html", context)


@login_required
def question_view(request, question_id):
    active_user = request.user

    question = get_object_or_404(Question, pk=question_id)

    context = {
        "question": question,
        "users_attempted": question.users_attempted.all().count(),
        "users_completed": question.users_completed.all().count(),
    }

    if question.users_completed.contains(active_user):
        context["solved"] = True
        context["answer"] = Answer.objects.filter(
            question__pk=question_id, user=active_user
        ).first()
    else:
        context["solved"] = False

    context["comments"] = QuestionComments.objects.filter(question__pk=question_id).order_by("post_time")
    context["comment_form"] = QuestionCommentForm()

    return render(request, "challenge/question_single.html", context)


@require_http_methods(["POST"])
@login_required
def question_post_comment(request, question_id):
    active_user = request.user
    question = get_object_or_404(Question, pk=question_id)
    form = QuestionCommentForm(request.POST)
    if form.is_valid():
        comment = QuestionComments(
            message=markdown(form.cleaned_data["message"]),
            user=active_user,
            question=question
        )
        comment.save()
    return redirect("challenge:question_view", question.pk)


@login_required
def question_like(request, question_id):
    active_user = request.user
    question = get_object_or_404(Question, pk=question_id)
    if question.likes.contains(active_user):
        question.likes.remove(active_user)
    else:
        question.likes.add(active_user)
    question.save()
    return redirect("challenge:question_view", question.pk)


@login_required
def answers_list(request, question_id):
    answers = Answer.objects.filter(question_id=question_id, tests_pass=True).order_by(
        "-upload_time"
    )

    paginator = Paginator(answers, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "page_obj": page_obj,
        "question": Question.objects.get(pk=question_id),
        "page_range": paginator.page_range,
    }
    return render(request, "challenge/answers_list.html", context)


@login_required
def answer_view(request, answer_id):
    active_user = request.user

    answer = get_object_or_404(Answer, pk=answer_id)
    question = get_object_or_404(Question, pk=answer.question.pk)

    if question.users_completed.contains(active_user):
        return render(
            request,
            "challenge/answer_single.html",
            {
                "answer": answer,
                "question": question,
                "active_user": request.user,
                "comment_form": AnswerCommentForm(),
                "comments": AnswerComments.objects.filter(answer__pk=answer_id).order_by("post_time"),
            },
        )

    messages.info(
        request, "You need to answer the question first to look at the other answer"
    )
    return redirect("challenge:question_view", question.pk)


@login_required
def answer_submit(request, question_id):
    # FIXME: repetition of code
    question = get_object_or_404(Question, pk=question_id)
    active_user = request.user

    if request.method == "POST":
        question.users_attempted.add(active_user)

        # Extract details from the POST request
        post = json.loads(request.body.decode("utf-8"))

        test_case = prepare_test_case(question.test_case)
        answer = post["answer"]
        pk = post["pk"]

        # run code
        code_run_result = run_code(answer, test_case)["run"]

        if code_run_result["code"] == 0:
            # all tests pass
            question.users_completed.add(active_user)

            if pk == -1:
                # create new answer
                answer_object = Answer(
                    question=question, answer=answer, user=active_user, tests_pass=True
                )
                answer_object.save()

            else:
                # update existing answer
                answer_object = get_object_or_404(Answer, pk=pk)
                answer_object.answer = answer
                answer_object.tests_pass = True
                answer_object.save()

            code_run_result["pk"] = answer_object.pk

            if post["redirect"]:
                messages.success(
                    request, "Congratulations  🎉🎊\nYou have Solved the given Question"
                )
            return JsonResponse(code_run_result)
        else:
            # tests dont pass but save the code
            question.users_completed.remove(active_user)

            if pk == -1:
                # create new answer
                answer_object = Answer(
                    question=question, answer=answer, user=active_user, tests_pass=False
                )
                answer_object.save()

            else:
                # update existing answer
                answer_object = get_object_or_404(Answer, pk=pk)
                answer_object.answer = answer
                answer_object.tests_pass = False
                answer_object.save()

            code_run_result["pk"] = answer_object.pk

            return JsonResponse(code_run_result)

    # get request processing
    context = {"form": AnswerForm(), "question": question}

    try:
        context["answer"] = Answer.objects.get(user=active_user, question=question)
    except ObjectDoesNotExist:
        context["answer"] = None

    return render(request, "challenge/answer_submit.html", context)


@require_http_methods(["POST"])
@login_required
def answer_post_comment(request, answer_id):
    print("YES ANSWER POST COMMENT")
    active_user = request.user
    answer = get_object_or_404(Answer, pk=answer_id)
    form = AnswerCommentForm(request.POST)
    if form.is_valid():
        comment = AnswerComments(
            message=markdown(form.cleaned_data["message"]),
            user=active_user,
            answer=answer
        )
        comment.save()
    return redirect("challenge:answer_view", answer.pk)


@login_required
def answer_like(request, answer_id):
    active_user = request.user
    answer = get_object_or_404(Answer, pk=answer_id)
    if answer.likes.contains(active_user):
        answer.likes.remove(active_user)
    else:
        answer.likes.add(active_user)
    answer.save()
    return redirect("challenge:answer_view", answer.pk)
