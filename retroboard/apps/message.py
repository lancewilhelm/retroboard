from retroboard import App, Choice, Color, Number, Text


class Message(App):
    """Your own words, which scroll when they do not fit."""

    fps = 30

    message = Text("Hello from RetroBoard")
    size = Choice("7x13B", {"5x7": "Small", "7x13B": "Medium", "10x20": "Large"})
    color = Color("#ffd246")
    speed = Number(30, min=5, max=120, step=5, unit="LEDs per second")

    def draw(self, canvas, t):
        canvas.scroll(self.message, t, color=self.color, font=self.size, speed=self.speed)
