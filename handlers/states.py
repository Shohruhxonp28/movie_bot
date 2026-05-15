from aiogram.fsm.state import State, StatesGroup


class AddMovieStates(StatesGroup):
    waiting_for_video = State()
    waiting_for_title = State()
    waiting_for_code = State()
    waiting_for_description = State()
    waiting_for_year = State()
    waiting_for_genre = State()
    confirming = State()


class DeleteMovieStates(StatesGroup):
    waiting_for_code = State()
    confirming = State()


class AddChannelStates(StatesGroup):
    waiting_for_channel_id = State()
    waiting_for_channel_name = State()
    waiting_for_invite_link = State()
    confirming = State()


class RemoveChannelStates(StatesGroup):
    waiting_for_channel_id = State()
    confirming = State()


class SearchStates(StatesGroup):
    waiting_for_query = State()
