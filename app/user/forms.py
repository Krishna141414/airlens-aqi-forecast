from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, SubmitField
from wtforms.validators import DataRequired, Optional


class PredictForm(FlaskForm):
    city = SelectField("City", validators=[DataRequired()])
    origin_date = DateField("Forecast origin (optional)", validators=[Optional()])
    submit = SubmitField("Forecast the next day")
