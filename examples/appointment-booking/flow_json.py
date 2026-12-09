"""The booking Flow: pick a service and a date, pick one of the times that are really free, done.

Every screen except the last hands control to the server (`DataExchangeAction`), which is what makes
the available times always correct: the list is computed from the database when the customer asks.
"""

from pywa_async.types.flows import *

services = ScreenData(
    key="services",
    example=[DataSource(id="haircut", title="Haircut (30 min)")],
)
min_date = ScreenData(key="min_date", example="2026-01-01")
max_date = ScreenData(key="max_date", example="2026-01-31")
unavailable_dates = ScreenData(key="unavailable_dates", example=["2026-01-02"])

book_screen = Screen(
    id="BOOK",
    title="Book an appointment",
    data=[services, min_date, max_date, unavailable_dates],
    layout=Layout(
        children=[
            TextSubheading(text="What and when?"),
            service := Dropdown(
                name="service", label="Service", required=True, data_source=services.ref
            ),
            date := DatePicker(
                name="date",
                label="Date",
                required=True,
                min_date=min_date.ref,
                max_date=max_date.ref,
                unavailable_dates=unavailable_dates.ref,
            ),
            Footer(
                label="See free times",
                on_click_action=DataExchangeAction(
                    payload={"service": service.ref, "date": date.ref}
                ),
            ),
        ]
    ),
)

slots = ScreenData(key="slots", example=[DataSource(id="09:00", title="09:00")])
chosen_service = ScreenData(key="service", example="haircut")
chosen_date = ScreenData(key="date", example="2026-01-01")
heading = ScreenData(key="heading", example="Free times on Sunday, 1 Jan")

times_screen = Screen(
    id="TIMES",
    title="Pick a time",
    data=[slots, chosen_service, chosen_date, heading],
    layout=Layout(
        children=[
            TextSubheading(text=heading.ref),
            time := RadioButtonsGroup(
                name="time", label="Time", required=True, data_source=slots.ref
            ),
            Footer(
                label="Book it",
                on_click_action=DataExchangeAction(
                    payload={
                        "service": chosen_service.ref,
                        "date": chosen_date.ref,
                        "time": time.ref,
                    }
                ),
            ),
        ]
    ),
)

summary = ScreenData(key="summary", example="Haircut, Sunday 1 Jan at 09:00")
booking_id = ScreenData(key="booking_id", example="12")

done_screen = Screen(
    id="DONE",
    title="You're booked",
    terminal=True,
    success=True,
    data=[summary, booking_id],
    layout=Layout(
        children=[
            TextHeading(text="See you soon! ✅"),
            TextBody(text=summary.ref),
            Footer(
                label="Done",
                on_click_action=CompleteAction(payload={"booking_id": booking_id.ref}),
            ),
        ]
    ),
)

booking_flow = FlowJSON(
    version="7.2",
    data_api_version="3.0",
    routing_model={"BOOK": ["TIMES"], "TIMES": ["DONE"], "DONE": []},
    screens=[book_screen, times_screen, done_screen],
)
