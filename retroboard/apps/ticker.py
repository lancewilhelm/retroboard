from urllib.parse import quote

from retroboard import App, Choice, Text, get_json

UP, DOWN = "#28d250", "#ff4632"


class Ticker(App):
    """The price of a stock or a currency, with its chart. Data from Yahoo Finance."""

    fps = 2
    refresh = 120

    symbol = Text("ETH-USD", help="As on Yahoo Finance, such as AAPL or BTC-USD", max_length=20)
    period = Choice("1d", {"1d": "1 day", "5d": "5 days", "1mo": "1 month", "1y": "1 year"})

    def fetch(self):
        symbol = self.symbol.strip().upper()
        steps = {"1d": "15m", "5d": "1h", "1mo": "1d", "1y": "1wk"}
        answer = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol, safe='')}",
                          range=self.period, interval=steps[self.period])
        result = answer["chart"]["result"][0]
        closes = result["indicators"]["quote"][0].get("close", [])
        price = result["meta"]["regularMarketPrice"]
        return {"symbol": symbol, "price": price,
                "before": result["meta"].get("chartPreviousClose") or price,
                "closes": [close for close in closes if close is not None]}

    def draw(self, canvas, t):
        price, before = self.data["price"], self.data["before"]
        change = (price - before) / before * 100
        color = UP if change >= 0 else DOWN
        canvas.text(self.data["symbol"], 1, 1)
        canvas.text(f"{change:+.1f}%", 63, 2, color, font="tom-thumb", align="right")
        decimals = 0 if price >= 100_000 else 2 if price >= 1 else 4
        canvas.text(f"{price:,.{decimals}f}", 1, 10, "#ffd246")
        self.draw_chart(canvas, self.data["closes"], color)

    @staticmethod
    def draw_chart(canvas, closes, color, top=19):
        if len(closes) < 2:
            return
        low, high = min(closes), max(closes)
        bottom = canvas.height - 1
        dim = [int(color[i:i + 2], 16) // 6 for i in (1, 3, 5)]
        last = None
        for x in range(canvas.width):
            close = closes[round(x * (len(closes) - 1) / (canvas.width - 1))]
            y = round(bottom - (close - low) / ((high - low) or 1) * (bottom - top))
            canvas.line(x, y, x, bottom, dim)
            canvas.line(x, y, x, y if last is None else last + (y > last) - (y < last), color)
            last = y
