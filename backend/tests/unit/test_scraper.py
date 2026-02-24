"""スクレイパーの振る舞いテスト."""

from pathlib import Path

from app.infra.scraper import parse_current_number

FIXTURES = Path(__file__).parent.parent / "fixtures"

EXPECTED_NUMBER = 52


class TestParseCurrentNumber:
    """HTMLから現在の呼び出し番号をパースするとき."""

    def test_should_return_number_when_valid_html(self) -> None:
        """呼び出し番号が表示されているHTMLのとき、番号を返すこと."""
        html = (FIXTURES / "current_number_52.html").read_text()
        result = parse_current_number(html)
        assert result == EXPECTED_NUMBER

    def test_should_return_none_when_outside_hours(self) -> None:
        """受付時間外の案内が表示されているとき、Noneを返すこと."""
        html = (FIXTURES / "outside_hours.html").read_text()
        result = parse_current_number(html)
        assert result is None

    def test_should_return_none_when_no_smpcurrent_element(self) -> None:
        """smpcurrent要素が存在しないとき、Noneを返すこと."""
        html = (FIXTURES / "no_smpcurrent.html").read_text()
        result = parse_current_number(html)
        assert result is None

    def test_should_return_none_when_empty_html(self) -> None:
        """空文字列のとき、Noneを返すこと."""
        result = parse_current_number("")
        assert result is None
