"""通知ロジックの振る舞いテスト."""

import pytest

from app.domain.notification import NotificationResult, check_notification, get_notification_message


class TestGetNotificationMessage:
    """通知メッセージを取得するとき."""

    def test_should_urge_visit_when_5_remaining(self) -> None:
        """5番前のとき、クリニックへの来院を促すメッセージを返すこと."""
        msg = get_notification_message(5)
        assert msg == "あなたの番号まであと5人です。そろそろクリニックにお越しください。"

    def test_should_return_count_message_when_4_remaining(self) -> None:
        """4番前のとき、残り人数メッセージを返すこと."""
        msg = get_notification_message(4)
        assert msg == "あなたの番号まであと4人です。"

    def test_should_return_count_message_when_3_remaining(self) -> None:
        """3番前のとき、残り人数メッセージを返すこと."""
        msg = get_notification_message(3)
        assert msg == "あなたの番号まであと3人です。"

    def test_should_warn_imminent_when_2_remaining(self) -> None:
        """2番前のとき、まもなく呼ばれる旨のメッセージを返すこと."""
        msg = get_notification_message(2)
        assert msg == "あなたの番号まであと2人です。まもなく呼ばれます。"

    def test_should_announce_next_when_1_remaining(self) -> None:
        """1番前のとき、次が自分の番であるメッセージを返すこと."""
        msg = get_notification_message(1)
        assert msg == "次があなたの番号です!"

    def test_should_raise_error_when_0_remaining(self) -> None:
        """0を指定したとき、ValueErrorを送出すること."""
        with pytest.raises(ValueError, match="remaining must be between 1 and 5"):
            get_notification_message(0)

    def test_should_raise_error_when_out_of_range(self) -> None:
        """範囲外(6以上)を指定したとき、ValueErrorを送出すること."""
        with pytest.raises(ValueError, match="remaining must be between 1 and 5"):
            get_notification_message(6)


class TestCheckNotification:
    """通知判定を行うとき."""

    def test_should_return_reached_when_current_equals_reservation(self) -> None:
        """現在番号が予約番号に到達したとき、REACHEDを返すこと."""
        result = check_notification(
            current_number=57, reservation_number=57, last_notified_number=56
        )
        assert result == NotificationResult.REACHED

    def test_should_return_reached_when_current_exceeds_reservation(self) -> None:
        """現在番号が予約番号を超えたとき、REACHEDを返すこと."""
        result = check_notification(
            current_number=60, reservation_number=57, last_notified_number=56
        )
        assert result == NotificationResult.REACHED

    def test_should_return_notify_when_5_before(self) -> None:
        """5番前で未通知のとき、NOTIFYを返すこと."""
        result = check_notification(
            current_number=52, reservation_number=57, last_notified_number=0
        )
        assert result == NotificationResult.NOTIFY

    def test_should_return_notify_when_1_before(self) -> None:
        """1番前で前回通知が55のとき、NOTIFYを返すこと."""
        result = check_notification(
            current_number=56, reservation_number=57, last_notified_number=55
        )
        assert result == NotificationResult.NOTIFY

    def test_should_return_none_when_6_before(self) -> None:
        """6番前(通知範囲外)のとき、NONEを返すこと."""
        result = check_notification(
            current_number=51, reservation_number=57, last_notified_number=0
        )
        assert result == NotificationResult.NONE

    def test_should_return_none_when_already_notified(self) -> None:
        """同じ番号で既に通知済みのとき、NONEを返すこと."""
        result = check_notification(
            current_number=52, reservation_number=57, last_notified_number=52
        )
        assert result == NotificationResult.NONE

    def test_should_return_none_when_far_away(self) -> None:
        """まだ遠い番号のとき、NONEを返すこと."""
        result = check_notification(
            current_number=10, reservation_number=57, last_notified_number=0
        )
        assert result == NotificationResult.NONE

    def test_should_return_reached_regardless_of_last_notified(self) -> None:
        """到達時はlast_notified_numberに関わらずREACHEDを返すこと."""
        result = check_notification(
            current_number=57, reservation_number=57, last_notified_number=57
        )
        assert result == NotificationResult.REACHED
