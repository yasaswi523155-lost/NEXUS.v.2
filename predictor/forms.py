from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from ml.features import CATEGORICAL, SPEED_LIMITS

def _choices(values):
    return [("", "-- select --")] + [(v, v) for v in values]

class PredictionForm(forms.Form):
    weather = forms.ChoiceField(choices=_choices(CATEGORICAL["weather"]))
    road_type = forms.ChoiceField(choices=_choices(CATEGORICAL["road_type"]))
    light = forms.ChoiceField(label="Light condition", choices=_choices(CATEGORICAL["light"]))
    vehicle_type = forms.ChoiceField(choices=_choices(CATEGORICAL["vehicle_type"]))
    area_type = forms.ChoiceField(label="Location type", choices=_choices(CATEGORICAL["area_type"]))
    speed_limit = forms.TypedChoiceField(label="Speed limit (mph)", coerce=int,
                                         choices=[("", "-- select --")] + [(s, s) for s in SPEED_LIMITS])
    hour = forms.IntegerField(label="Hour of day (0-23)", min_value=0, max_value=23,
                              error_messages={"min_value": "Hour must be between 0 and 23.",
                                              "max_value": "Hour must be between 0 and 23.",
                                              "invalid": "Enter a whole number from 0 to 23."})

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-select" if isinstance(f, (forms.ChoiceField,)) else "form-control"
            f.error_messages.setdefault("required", "This field is required - please choose a value.")

    def clean(self):
        d = super().clean()
        if d.get("area_type") == "Urban" and d.get("speed_limit") == 70:
            self.add_error("speed_limit", "A 70 mph limit is not realistic for an urban area. Choose a lower limit or change the location type.")
        if d.get("vehicle_type") == "Bicycle" and d.get("speed_limit") == 70:
            self.add_error("vehicle_type", "Bicycles are not normally allowed on 70 mph roads. Choose another vehicle or speed limit.")
        return d

class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=False)
    class Meta:
        model = User
        fields = ("username", "email")
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-control"
