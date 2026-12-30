"""Particle system for visual effects."""
import math
import random

from gui.scene import PIXEL


class Particle:
    """A single square speck that shrinks as it ages."""

    def __init__(self, pos, velocity, color, lifetime, size=1, gravity=0):
        """Initialize particle.

        Args:
            pos: Starting position (x, y)
            velocity: Velocity (vx, vy) in pixels per second
            color: RGB color tuple
            lifetime: Lifetime in seconds
            size: Starting size in art pixels
            gravity: Downward pull in pixels per second, per second
        """
        self.pos = list(pos)
        self.velocity = list(velocity)
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.size = size
        self.gravity = gravity

    def update(self, dt):
        """Update particle.

        Args:
            dt: Delta time in seconds
        """
        self.velocity[1] += self.gravity * dt
        self.pos[0] += self.velocity[0] * dt
        self.pos[1] += self.velocity[1] * dt
        self.lifetime -= dt

    def is_dead(self):
        """Check if particle is dead."""
        return self.lifetime <= 0

    def draw(self, screen):
        """Draw particle to screen, on the same pixel grid as everything else.

        The color has no alpha on purpose: drawing one straight onto the macOS
        window would leave see-through dark specks.
        """
        if self.is_dead():
            return
        size = math.ceil(self.size * self.lifetime / self.max_lifetime) * PIXEL
        x, y = (int(c) // PIXEL * PIXEL for c in self.pos)
        screen.fill(self.color, (x, y, size, size))


class ParticleSystem:
    """Manages particle effects."""

    def __init__(self):
        """Initialize particle system."""
        self.particles = []

    def emit_sparkles(self, pos, count=20):
        """Emit sparkle particles (for entry).

        Args:
            pos: Center position (x, y)
            count: Number of particles
        """
        for _ in range(count):
            angle = random.random() * math.pi * 2
            speed = random.uniform(50, 150)
            velocity = (
                math.cos(angle) * speed,
                math.sin(angle) * speed - 100  # Upward bias
            )
            color = random.choice([
                (255, 215, 0),   # Gold
                (255, 255, 255), # White
                (255, 182, 193), # Pink
                (135, 206, 250), # Sky blue
            ])
            particle = Particle(
                pos=pos,
                velocity=velocity,
                color=color,
                lifetime=random.uniform(0.5, 1.0),
                size=random.randint(1, 2),
                gravity=200
            )
            self.particles.append(particle)

    def emit_dust(self, pos):
        """Emit dust puff (for walking).

        Args:
            pos: Position (x, y)
        """
        for _ in range(2):
            velocity = (
                random.uniform(-15, 15),
                random.uniform(-14, -4)
            )
            particle = Particle(
                pos=pos,
                velocity=velocity,
                color=(226, 196, 158),  # A little lighter than the floor
                lifetime=random.uniform(0.2, 0.35)
            )
            self.particles.append(particle)

    def emit_exit_poof(self, pos, count=15):
        """Emit poof effect (for exit).

        Args:
            pos: Center position (x, y)
            count: Number of particles
        """
        for _ in range(count):
            angle = random.random() * math.pi * 2
            speed = random.uniform(30, 80)
            velocity = (
                math.cos(angle) * speed,
                math.sin(angle) * speed
            )
            particle = Particle(
                pos=pos,
                velocity=velocity,
                color=random.choice([(240, 232, 220), (208, 196, 188)]),
                lifetime=random.uniform(0.3, 0.6),
                size=random.randint(1, 3)
            )
            self.particles.append(particle)

    def emit_active_glow(self, pos):
        """Emit subtle glow particles (for active window).

        Args:
            pos: Position above character (x, y)
        """
        angle = random.random() * math.pi * 2
        distance = random.uniform(10, 20)
        offset_x = math.cos(angle) * distance
        offset_y = math.sin(angle) * distance

        particle = Particle(
            pos=(pos[0] + offset_x, pos[1] + offset_y),
            velocity=(0, -20),  # Float upward
            color=(255, 224, 120),  # Gold
            lifetime=random.uniform(0.6, 1.0)
        )
        self.particles.append(particle)

    def update(self, dt):
        """Update all particles.

        Args:
            dt: Delta time in seconds
        """
        # Filter alive particles instead of removing dead ones (O(n) instead of O(n²))
        alive_particles = []
        for particle in self.particles:
            particle.update(dt)
            if not particle.is_dead():
                alive_particles.append(particle)
        self.particles = alive_particles

    def draw(self, screen):
        """Draw all particles.

        Args:
            screen: Pygame surface
        """
        for particle in self.particles:
            particle.draw(screen)

    def clear(self):
        """Clear all particles."""
        self.particles.clear()
