import subprocess
import importlib
import logging
import pygame
import os
import re


def _build_logger() -> logging.Logger:
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("[%(model)s] %(message)s"))
        logger.addHandler(handler)

    logger.propagate = False
    return logger


LOGGER = _build_logger()

class Meji:
    def __init__(self, model, path=None):
        self.model = model
        self.logger = logging.LoggerAdapter(LOGGER, {"model": self.model})
        
        if path:
            self.path = path
        else:
            self.path = f"./animations/{model}"
        
        if not os.path.isdir(self.path):
            raise ValueError(f"Path {self.path} does not exist or is not a directory.")
        
        self.coordinates = (0, 0)
        self.animations = {}
        self.logger.info("Initialized Meji with model '%s' at path %s", self.model, self.path)

    def set_state(self, state):
        if state != getattr(self, "state", None):
            self.current_frame_index = 0
        self.state = state

    def get_current_animation(self):
        animation_name = getattr(self, "state", None)
        if animation_name in self.animations:
            return animation_name

        if self.animations:
            return next(iter(self.animations))

        return None

    def get_current_frame(self):
        if self.state is None:
            return None

        frames = self.animations.get(self.state, [])
        if not frames:
            return None

        frame_index = self.current_frame_index % len(frames)
        return frames[frame_index]

    def advance_frame(self):
        if self.state is None:
            return

        frame_count = len(self.animations.get(self.state, []))
        if frame_count:
            self.current_frame_index = (self.current_frame_index + 1) % frame_count

    def draw(self, target_surface):
        frame = self.get_current_frame()
        render_position = (self.coordinates[0] - 512/2, self.coordinates[1] + 1200 - 512)
        if frame is not None:
            target_surface.blit(frame, render_position)
    
    def add_animation(self, animation_name):
        ## Load animation frames
        frame_pattern = re.compile(r"^frame_(\d{4})\.[^.]+$")
        frames = []

        for entry in sorted(os.scandir(os.path.join(self.path, animation_name)), key=lambda item: item.name):
            if not entry.is_file():
                continue

            match = frame_pattern.match(entry.name)
            if not match:
                continue

            frames.append((int(match.group(1)), entry.path))

        if not frames:
            self.logger.warning(f"No frame files matching frame_####.* found in {os.path.join(self.path, animation_name)}")
        else:
            self.logger.info(f"Found {len(frames)} frame(s) in {os.path.join(self.path, animation_name)}")

        frames.sort(key=lambda frame: frame[0])

        for expected_frame, (frame_number, _) in enumerate(frames, start=frames[0][0]):
            if frame_number != expected_frame:
                self.logger.warning(f"Frame jump detected in {os.path.join(self.path, animation_name)}: expected frame {expected_frame:04d} but found frame {frame_number:04d}")

        self.animations[animation_name] = [self._load_frame(frame_path) for _, frame_path in frames]

        self.logger.info("Loaded animation '%s' from %s", animation_name, os.path.join(self.path, animation_name))

    def _load_frame(self, frame_path):
        image_module = importlib.import_module("PIL.Image")

        with image_module.open(frame_path) as image:
            rgba_image = image.convert("RGBA")
            surface = pygame.image.frombuffer(rgba_image.tobytes(), rgba_image.size, "RGBA")
            return surface.convert_alpha()

class TwoB(Meji):
    def __init__(self):
        super().__init__("2B")

        ## Initialize 2B-specific animations
        self.add_animation("walk_left")
        self.add_animation("walk_right")
        self.current_frame_index = 0
        self.set_state("walk_left")

    def walk_left(self):
        self.set_state("walk_left")
        self.coordinates = (self.coordinates[0] - 10, self.coordinates[1])
        self.advance_frame()


    def walk_right(self):
        self.set_state("walk_right")
        self.coordinates = (self.coordinates[0] + 10, self.coordinates[1])
        self.advance_frame()
