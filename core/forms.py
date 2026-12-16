from django import forms


class BootstrapMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, forms.CheckboxInput):
                cls = "form-check-input"
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                cls = "form-select"
            else:
                cls = "form-control"
            w.attrs["class"] = f"{w.attrs.get('class', '')} {cls}".strip()


def date_widget():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
