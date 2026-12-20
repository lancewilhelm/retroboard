import math
import random

from retroboard import App, Number


class Stars(App):
    """Colored stars that fade in and out."""

    fps = 30

    amount = Number(40, min=5, max=300, step=5, unit="stars")
    lifetime = Number(1.5, min=0.5, max=10, step=0.5, unit="seconds")

    def start(self):
        self.stars = []  # (x, y, color, time of birth)

    def draw(self, canvas, t):
        self.stars = [star for star in self.stars if t - star[3] < self.lifetime]
        births = self.amount / self.lifetime / self.fps  # Per frame, so that the births spread out evenly.
        for _ in range(int(births) + (random.random() < births % 1)):
            if len(self.stars) < self.amount:
                color = [random.randrange(256) for _ in range(3)]
                self.stars.append((random.randrange(canvas.width), random.randrange(canvas.height), color, t))
        for x, y, color, born in self.stars:
            light = math.sin((t - born) / self.lifetime * math.pi)
            canvas.pixel(x, y, [channel * light for channel in color])
