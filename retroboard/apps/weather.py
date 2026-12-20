from retroboard import App, Choice, Text, get_json

SUN, MOON, CLOUD, RAIN, SNOW, BOLT = "#ffc828", "#c8d2ff", "#aab4be", "#50a0ff", "#ffffff", "#ffe650"


class Weather(App):
    """The current weather, with the high and low of the day. Data from Open-Meteo."""

    fps = 2
    refresh = 600

    place = Text("New York", help="A city or a postal code", max_length=80)
    units = Choice("fahrenheit", {"fahrenheit": "Fahrenheit", "celsius": "Celsius"})

    def fetch(self):
        found = get_json("https://geocoding-api.open-meteo.com/v1/search", name=self.place, count=1)
        if not found.get("results"):
            raise OSError(f"There is no place called '{self.place}'")
        place = found["results"][0]
        forecast = get_json(
            "https://api.open-meteo.com/v1/forecast", latitude=place["latitude"], longitude=place["longitude"],
            current="temperature_2m,weather_code,is_day", daily="temperature_2m_max,temperature_2m_min",
            temperature_unit=self.units, timezone="auto", forecast_days=1)
        now, day = forecast["current"], forecast["daily"]
        return {"name": place["name"], "code": now["weather_code"], "is_day": now["is_day"],
                "now": round(now["temperature_2m"]),
                "high": round(day["temperature_2m_max"][0]), "low": round(day["temperature_2m_min"][0])}

    def draw(self, canvas, t):
        self.draw_sky(canvas, self.data["code"], self.data["is_day"])
        canvas.text(f"{self.data['now']}°", 63, 5, font="9x15B", align="right")
        range_text = f"{self.data['high']}/{self.data['low']}"
        canvas.text(range_text, 63, 25, "#ff9650", align="right")
        room = 58 - canvas.text_width(range_text)
        name = self.data["name"].upper()
        while canvas.text_width(name, "tom-thumb") > room:
            name = name[:-1]
        canvas.text(name, 1, 26, "#78c8ff", font="tom-thumb")

    @staticmethod
    def draw_sky(canvas, code, is_day):
        """Draw a picture for a WMO weather code in the top left 26 by 22 LEDs."""
        if code <= 2:
            canvas.circle(12, 10, 6, SUN if is_day else MOON)
            if not is_day:
                canvas.circle(15, 8, 5, "#000000")
            elif code == 0:
                for x, y in ((12, 1), (12, 19), (3, 10), (21, 10), (5, 3), (19, 3), (5, 17), (19, 17)):
                    canvas.pixel(x, y, SUN)
        if code == 0:
            return
        top = 8 if code <= 2 else 4
        canvas.circle(8, top + 5, 3, CLOUD)
        canvas.circle(13, top + 3, 4, CLOUD)
        canvas.circle(18, top + 5, 3, CLOUD)
        canvas.rect(7, top + 5, 12, 4, CLOUD)
        if code in (45, 48):  # Fog
            for y in (15, 18):
                canvas.line(5, y, 21, y, CLOUD)
        elif code in (71, 73, 75, 77, 85, 86):
            for x, y in ((8, 15), (13, 17), (18, 15), (10, 20), (16, 20)):
                canvas.pixel(x, y, SNOW)
        elif code >= 95:
            canvas.line(14, 14, 11, 17, BOLT)
            canvas.line(11, 17, 14, 17, BOLT)
            canvas.line(14, 17, 11, 21, BOLT)
        elif code >= 51:
            for x in (8, 13, 18):
                canvas.line(x, 15, x - 2, 19, RAIN)
