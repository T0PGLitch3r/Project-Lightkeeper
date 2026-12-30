"""The emotes of one's own are a mod, which is not there: nothing of it is known."""

OURS = "lightkeeper emotes"


class Emotes:
    folder = sound = None

    def __init__(self, session):
        self.session = session

    def tick(self):
        """Nothing to do."""

    def answered(self, text):
        """There is nobody in the client who could say something."""

    def equip(self, role, place, number):
        return False

    def spread(self, role):
        """Nothing to give away."""

    def line(self):
        return "sound", 0, 0, 0
