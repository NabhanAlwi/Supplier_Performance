from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

HOME_BY_ROLE = {
    "admin": "accounts:user_list",
    "staff": "procurement:po_list",
    "owner": "evaluation:dashboard",
}


@login_required
def home(request):
    return redirect(HOME_BY_ROLE[request.user.role])
