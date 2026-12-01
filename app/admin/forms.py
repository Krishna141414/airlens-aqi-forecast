from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import SubmitField


class UploadForm(FlaskForm):
    file = FileField("City-day CSV", validators=[FileRequired("Choose a CSV file."), FileAllowed(["csv"], "Only .csv files can be imported.")])
    submit = SubmitField("Import")
