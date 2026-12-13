from django.contrib import messages
from django.shortcuts import redirect, render
from .forms import PaperForm, RisUploadForm
from .importers import import_reference_file
from .models import Paper


def add_paper(request):
    form = PaperForm()
    upload_form = RisUploadForm()
    summary = None
    input_mode = request.POST.get("input_mode", "manual")

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "import_ris" or input_mode == "ris":
            input_mode = "ris"
            upload_form = RisUploadForm(request.POST, request.FILES)
            if upload_form.is_valid():
                uploaded_file = upload_form.cleaned_data["ris_file"]
                content = uploaded_file.read().decode("utf-8", errors="replace")
                summary = import_reference_file(uploaded_file.name, content)
                messages.success(
                    request,
                    f"Import finished: {summary.created} added, "
                    f"{summary.duplicates} duplicates skipped, "
                    f"{summary.skipped} skipped.",
                )
        else:
            input_mode = "manual"
            form = PaperForm(request.POST)
            if form.is_valid():
                saved_paper = form.save()
                messages.success(
                    request,
                    f'Added new paper: "{saved_paper.title}" ({saved_paper.year}).',
                )
                return redirect("add_paper")

    papers = Paper.objects.all().order_by("-created_at")
    return render(
        request,
        "papers/add_paper.html",
        {
            "form": form,
            "upload_form": upload_form,
            "summary": summary,
            "input_mode": input_mode,
            "papers": papers,
        },
    )