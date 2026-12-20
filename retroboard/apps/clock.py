from datetime import datetime

from retroboard import App, Choice, Color, Toggle


class Clock(App):
    """The time, with the date below it."""

    hours = Choice("12", {"12": "12 hours", "24": "24 hours"})
    seconds = Toggle(False, label="Show seconds")
    date = Toggle(True, label="Show the date")
    color = Color("#ffffff")
    date_color = Color("#78c8ff")

    def draw(self, canvas, t):
        now = datetime.now()
        time = f"{now:%H:%M}" if self.hours == "24" else f"{now:%I:%M}".lstrip("0")
        if self.seconds:
            time += f"{now:%S}".rjust(3, ":")
        canvas.text(time, y=7 if self.date else None, color=self.color, font="7x13B")
        if self.date:
            canvas.text(f"{now:%a %b} {now.day}".upper(), y=21, color=self.date_color)
