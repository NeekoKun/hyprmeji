#!/usr/bin/env python3

from meji import *
import argparse
import math
import os
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1200)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--max-frames", type=int, default=0, help="0 means run forever")
    parser.add_argument("--stream-stdout", action="store_true", help="Write RGBA raw frames to stdout")
    parser.add_argument("--headless", action="store_true", help="Render off-screen (for pipeline testing)")
    args = parser.parse_args()

    if args.headless:
        pygame.display.init()
        pygame.display.set_mode((1, 1), flags=pygame.HIDDEN)
        screen = pygame.Surface((args.width, args.height))
    else:
        pygame.init()
        screen = pygame.display.set_mode((args.width, args.height))
        pygame.display.set_caption("Simulation")

    clock = pygame.time.Clock()
    blit_surface = pygame.Surface((args.width, args.height), flags=pygame.SRCALPHA)

    y = 0.0
    frame_count = 0

    interrupted = False

    two_b = TwoB()
    two_b.add_animation("walk_left")
    two_b.add_animation("walk_right")

    try:
        while True:
            if not args.headless:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        return 0

            screen.fill((0, 0, 0))
            blit_surface.fill((0, 0, 0, 0))
            cx = int(args.width * 0.5 + math.cos(y) * 100)
            cy = int(args.height * 0.5 + math.sin(y) * 100)

            two_b.draw(blit_surface)
            two_b.walk_right()

            screen.blit(blit_surface, (0, 0))
            if not args.headless:
                pygame.display.flip()

            if args.stream_stdout:
                try:
                    sys.stdout.buffer.write(pygame.image.tobytes(blit_surface, "RGBA"))
                    sys.stdout.buffer.flush()
                except BrokenPipeError:
                    return 0

            y += 0.2
            frame_count += 1

            if args.max_frames > 0 and frame_count >= args.max_frames:
                break

            clock.tick(args.fps)
    except KeyboardInterrupt:
        interrupted = True
    finally:
        pygame.quit()

    return 130 if interrupted else 0


if __name__ == "__main__":
    raise SystemExit(main())