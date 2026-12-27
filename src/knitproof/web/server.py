"""L’écran de calcul, en HTML (CLA-209, ADR 0041). Lancer : `uvicorn knitproof.web.server:app`.

Les réponses voyagent dans le corps des requêtes : rien n’est conservé, ni écrit dans une URL.
"""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from knitproof.app.beanie_form import (
    BeanieAnswers,
    CalculatedBeanie,
    calculate_beanie,
    proposed_answers,
)
from knitproof.web.form_view import form_view
from knitproof.web.result_view import result_view

_HERE = Path(__file__).parent

app = FastAPI(title="knitproof", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=_HERE / "static"), name="static")

_templates = Jinja2Templates(
    env=Environment(
        loader=FileSystemLoader(_HERE / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
)


@app.exception_handler(RequestValidationError)
def unreadable_form(_request: Request, _error: RequestValidationError) -> RedirectResponse:
    """Un envoi qui ne vient pas de la page (un fichier, par exemple) : retour au formulaire."""
    return RedirectResponse("/", status_code=303)


@app.get("/")
def empty_form(request: Request) -> HTMLResponse:
    return _templates.TemplateResponse(
        request, "form.html", {"view": form_view(proposed_answers())}
    )


@app.post("/")
def filled_form(request: Request, answers: Annotated[BeanieAnswers, Form()]) -> HTMLResponse:
    """Le formulaire avec les réponses déjà données, pour les corriger."""
    return _templates.TemplateResponse(request, "form.html", {"view": form_view(answers)})


@app.post("/bonnet")
def beanie(request: Request, answers: Annotated[BeanieAnswers, Form()]) -> HTMLResponse:
    found = calculate_beanie(answers)
    if isinstance(found, CalculatedBeanie):
        return _templates.TemplateResponse(
            request, "result.html", {"view": result_view(found), "answers": answers}
        )
    return _templates.TemplateResponse(
        request, "form.html", {"view": form_view(answers, found)}, status_code=422
    )


@app.get("/bonnet")
def beanie_without_answers() -> RedirectResponse:
    """L’adresse du résultat ouverte seule : sans réponses, on revient au formulaire."""
    return RedirectResponse("/", status_code=303)
