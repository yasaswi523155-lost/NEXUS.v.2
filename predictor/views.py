import json
from pathlib import Path
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from ml.recommendations import recommend
from .forms import PredictionForm, RegisterForm
from .models import Prediction

def home(request):
    return render(request, "home.html")

def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        messages.success(request, "Account created. You are now logged in.")
        return redirect("predict")
    return render(request, "registration/register.html", {"form": form})

@login_required
def make_prediction(request):
    form = PredictionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            from ml.predict import predict
            res = predict(data)
        except (FileNotFoundError, ImportError, OSError) as e:
            messages.error(request, str(e))
            return render(request, "predict.html", {"form": form})
        rec = Prediction.objects.create(
            user=request.user, **data, probability=res["probability"], risk_level=res["risk_level"],
            factors=res["factors"], recommendations=recommend(data, res["risk_level"]))
        return redirect("result", pk=rec.pk)
    return render(request, "predict.html", {"form": form})

@login_required
def result(request, pk):
    rec = get_object_or_404(Prediction, pk=pk, user=request.user)   # only your own records
    return render(request, "result.html", {"rec": rec, "percent": round(rec.probability * 100, 1)})

@login_required
def history(request):
    return render(request, "history.html", {"records": Prediction.objects.filter(user=request.user)})

@login_required
def insights(request):
    from ml.hotspots import load_hotspots
    mpath = Path(__file__).resolve().parent.parent / "ml" / "artifacts" / "metrics.json"
    metrics = json.loads(mpath.read_text()) if mpath.exists() else None
    demo = bool(metrics and "demo_accidents" in metrics.get("data_file", ""))
    return render(request, "insights.html", {"hotspots": load_hotspots(), "metrics": metrics, "demo": demo})
