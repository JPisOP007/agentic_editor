import pygame
import random
import math

pygame.init()

# Screen dimensions
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Space Defender")

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
CYAN = (0, 255, 255)
MAGENTA = (255, 0, 255)
ORANGE = (255, 165, 0)
PURPLE = (128, 0, 128)

# Game settings
FPS = 60
clock = pygame.time.Clock()

# Player settings
PLAYER_SPEED = 7
BULLET_SPEED = 10
ENEMY_SPEED = 2

class Player:
    def __init__(self):
        self.x = SCREEN_WIDTH // 2 - 25
        self.y = SCREEN_HEIGHT - 80
        self.width = 50
        self.height = 50
        self.speed = PLAYER_SPEED
        self.health = 100
        self.max_health = 100
        self.bullets = []
        self.shoot_cooldown = 0
        
    def move(self, keys):
        if keys[pygame.K_LEFT] and self.x > 0:
            self.x -= self.speed
        if keys[pygame.K_RIGHT] and self.x < SCREEN_WIDTH - self.width:
            self.x += self.speed
        if keys[pygame.K_UP] and self.y > 0:
            self.y -= self.speed
        if keys[pygame.K_DOWN] and self.y < SCREEN_HEIGHT - self.height:
            self.y += self.speed
            
    def shoot(self, keys):
        if keys[pygame.K_SPACE] and self.shoot_cooldown <= 0:
            bullet = Bullet(self.x + self.width//2 - 2, self.y, -BULLET_SPEED, GREEN)
            self.bullets.append(bullet)
            self.shoot_cooldown = 10
            
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= 1
            
    def update_bullets(self):
        for bullet in self.bullets[:]:
            bullet.update()
            if bullet.y < 0:
                self.bullets.remove(bullet)
                
    def draw(self, screen):
        # Draw player as a spaceship
        points = [
            (self.x + self.width//2, self.y),
            (self.x, self.y + self.height),
            (self.x + self.width//4, self.y + self.height - 10),
            (self.x + self.width*3//4, self.y + self.height - 10),
            (self.x + self.width, self.y + self.height)
        ]
        pygame.draw.polygon(screen, CYAN, points)
        
        # Draw health bar
        bar_width = 60
        bar_height = 8
        health_ratio = self.health / self.max_health
        pygame.draw.rect(screen, RED, (self.x - 5, self.y - 15, bar_width, bar_height))
        pygame.draw.rect(screen, GREEN, (self.x - 5, self.y - 15, bar_width * health_ratio, bar_height))
        
        # Draw bullets
        for bullet in self.bullets:
            bullet.draw(screen)

class Enemy:
    def __init__(self, x, y, enemy_type=0):
        self.x = x
        self.y = y
        self.width = 40
        self.height = 40
        self.speed = ENEMY_SPEED + random.uniform(-1, 1)
        self.direction_x = random.choice([-1, 1])
        self.direction_y = 1
        self.health = 20 + enemy_type * 10
        self.max_health = self.health
        self.type = enemy_type
        self.shoot_cooldown = random.randint(30, 90)
        self.bullets = []
        
        # Different enemy types
        if enemy_type == 0:
            self.color = RED
            self.points = 10
        elif enemy_type == 1:
            self.color = ORANGE
            self.points = 20
            self.speed *= 1.5
        else:
            self.color = PURPLE
            self.points = 30
            self.speed *= 0.8
            self.width = 60
            self.height = 60
    
    def move(self):
        self.x += self.direction_x * self.speed
        self.y += self.direction_y * self.speed * 0.3
        
        if self.x <= 0 or self.x >= SCREEN_WIDTH - self.width:
            self.direction_x *= -1
            
    def shoot(self):
        if self.shoot_cooldown <= 0 and self.y < SCREEN_HEIGHT // 2:
            bullet = Bullet(self.x + self.width//2 - 2, self.y + self.height, BULLET_SPEED//2, RED)
            self.bullets.append(bullet)
            self.shoot_cooldown = random.randint(60, 120)
        
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= 1
            
    def update_bullets(self):
        for bullet in self.bullets[:]:
            bullet.update()
            if bullet.y > SCREEN_HEIGHT:
                self.bullets.remove(bullet)
    
    def draw(self, screen):
        # Draw enemy based on type
        if self.type == 0:
            pygame.draw.rect(screen, self.color, (self.x, self.y, self.width, self.height))
        elif self.type == 1:
            # Diamond shape
            points = [
                (self.x + self.width//2, self.y),
                (self.x + self.width, self.y + self.height//2),
                (self.x + self.width//2, self.y + self.height),
                (self.x, self.y + self.height//2)
            ]
            pygame.draw.polygon(screen, self.color, points)
        else:
            # Hexagon shape
            center_x = self.x + self.width//2
            center_y = self.y + self.height//2
            points = []
            for i in range(6):
                angle = i * 60 * math.pi / 180
                x = center_x + 25 * math.cos(angle)
                y = center_y + 25 * math.sin(angle)
                points.append((x, y))
            pygame.draw.polygon(screen, self.color, points)
        
        # Health bar
        if self.health < self.max_health:
            bar_width = self.width
            bar_height = 4
            health_ratio = self.health / self.max_health
            pygame.draw.rect(screen, RED, (self.x, self.y - 8, bar_width, bar_height))
            pygame.draw.rect(screen, GREEN, (self.x, self.y - 8, bar_width * health_ratio, bar_height))
        
        # Draw bullets
        for bullet in self.bullets:
            bullet.draw(screen)

class Bullet:
    def __init__(self, x, y, speed, color):
        self.x = x
        self.y = y
        self.width = 4
        self.height = 8
        self.speed = speed
        self.color = color
        
    def update(self):
        self.y += self.speed
        
    def draw(self, screen):
        pygame.draw.rect(screen, self.color, (self.x, self.y, self.width, self.height))

class Powerup:
    def __init__(self, x, y, powerup_type):
        self.x = x
        self.y = y
        self.width = 30
        self.height = 30
        self.type = powerup_type
        self.speed = 2
        
    def move(self):
        self.y += self.speed
        
    def draw(self, screen):
        if self.type == "health":
            pygame.draw.circle(screen, GREEN, (self.x + 15, self.y + 15), 15)
            pygame.draw.rect(screen, WHITE, (self.x + 10, self.y + 12, 10, 6))
            pygame.draw.rect(screen, WHITE, (self.x + 12, self.y + 10, 6, 10))
        elif self.type == "speed":
            pygame.draw.circle(screen, YELLOW, (self.x + 15, self.y + 15), 15)
            points = [(self.x + 15, self.y + 8), (self.x + 22, self.y + 22), (self.x + 8, self.y + 22)]
            pygame.draw.polygon(screen, WHITE, points)

class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.vx = random.uniform(-5, 5)
        self.vy = random.uniform(-5, 5)
        self.color = color
        self.life = 30
        self.max_life = 30
        
    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1
        
    def draw(self, screen):
        alpha = int(255 * (self.life / self.max_life))
        color = (*self.color, alpha) if len(self.color) == 3 else self.color
        size = max(1, int(4 * (self.life / self.max_life)))
        pygame.draw.circle(screen, color[:3], (int(self.x), int(self.y)), size)

class Game:
    def __init__(self):
        self.player = Player()
        self.enemies = []
        self.powerups = []
        self.particles = []
        self.score = 0
        self.level = 1
        self.game_over = False
        self.paused = False
        self.font = pygame.font.Font(None, 36)
        self.small_font = pygame.font.Font(None, 24)
        self.spawn_timer = 0
        self.powerup_timer = 0
        self.background_stars = [(random.randint(0, SCREEN_WIDTH), 
                                 random.randint(0, SCREEN_HEIGHT), 
                                 random.randint(1, 3)) for _ in range(100)]
        
    def spawn_enemies(self):
        self.spawn_timer += 1
        spawn_rate = max(30, 120 - self.level * 5)
        
        if self.spawn_timer >= spawn_rate:
            enemy_type = random.choices([0, 1, 2], weights=[60, 30, 10])[0]
            x = random.randint(0, SCREEN_WIDTH - 40)
            enemy = Enemy(x, -40, enemy_type)
            self.enemies.append(enemy)
            self.spawn_timer = 0
            
    def spawn_powerup(self):
        self.powerup_timer += 1
        if self.powerup_timer >= 600:  # Every 10 seconds
            powerup_type = random.choice(["health", "speed"])
            x = random.randint(0, SCREEN_WIDTH - 30)
            powerup = Powerup(x, -30, powerup_type)
            self.powerups.append(powerup)
            self.powerup_timer = 0
    
    def check_collisions(self):
        # Player bullets vs enemies
        for bullet in self.player.bullets[:]:
            for enemy in self.enemies[:]:
                if (bullet.x < enemy.x + enemy.width and
                    bullet.x + bullet.width > enemy.x and
                    bullet.y < enemy.y + enemy.height and
                    bullet.y + bullet.height > enemy.y):
                    
                    self.player.bullets.remove(bullet)
                    enemy.health -= 10
                    
                    # Create explosion particles
                    for _ in range(10):
                        particle = Particle(enemy.x + enemy.width//2, 
                                           enemy.y + enemy.height//2, YELLOW)
                        self.particles.append(particle)
                    
                    if enemy.health <= 0:
                        self.enemies.remove(enemy)
                        self.score += enemy.points
                        # Level up every 500 points
                        if self.score // 500 > self.level - 1:
                            self.level += 1
                    break
        
        # Enemy bullets vs player
        for enemy in self.enemies:
            for bullet in enemy.bullets[:]:
                if (bullet.x < self.player.x + self.player.width and
                    bullet.x + bullet.width > self.player.x and
                    bullet.y < self.player.y + self.player.height and
                    bullet.y + bullet.height > self.player.y):
                    
                    enemy.bullets.remove(bullet)
                    self.player.health -= 10
                    
                    # Create damage particles
                    for _ in range(5):
                        particle = Particle(self.player.x + self.player.width//2,
                                           self.player.y + self.player.height//2, RED)
                        self.particles.append(particle)
        
        # Enemies vs player
        for enemy in self.enemies:
            if (self.player.x < enemy.x + enemy.width and
                self.player.x + self.player.width > enemy.x and
                self.player.y < enemy.y + enemy.height and
                self.player.y + self.player.height > enemy.y):
                
                self.player.health -= 20
                self.enemies.remove(enemy)
                
                # Create collision particles
                for _ in range(15):
                    particle = Particle(enemy.x + enemy.width//2,
                                       enemy.y + enemy.height//2, WHITE)
                    self.particles.append(particle)
        
        # Powerups vs player
        for powerup in self.powerups[:]:
            if (self.player.x < powerup.x + powerup.width and
                self.player.x + self.player.width > powerup.x and
                self.player.y < powerup.y + powerup.height and
                self.player.y + powerup.height > powerup.y):
                
                if powerup.type == "health":
                    self.player.health = min(self.player.max_health, self.player.health + 30)
                elif powerup.type == "speed":
                    self.player.speed = min(10, self.player.speed + 1)
                
                self.powerups.remove(powerup)
        
        # Check game over
        if self.player.health <= 0:
            self.game_over = True
    
    def update(self, keys):
        if self.game_over:
            if keys[pygame.K_r]:
                self.restart()
            return
            
        if keys[pygame.K_p]:
            self.paused = not self.paused
            
        if self.paused:
            return
        
        # Update player
        self.player.move(keys)
        self.player.shoot(keys)
        self.player.update_bullets()
        
        # Update enemies
        for enemy in self.enemies[:]:
            enemy.move()
            enemy.shoot()
            enemy.update_bullets()
            if enemy.y > SCREEN_HEIGHT:
                self.enemies.remove(enemy)
        
        # Update powerups
        for powerup in self.powerups[:]:
            powerup.move()
            if powerup.y > SCREEN_HEIGHT:
                self.powerups.remove(powerup)
        
        # Update particles
        for particle in self.particles[:]:
            particle.update()
            if particle.life <= 0:
                self.particles.remove(particle)
        
        # Update background stars
        for i, (x, y, speed) in enumerate(self.background_stars):
            new_y = y + speed
            if new_y > SCREEN_HEIGHT:
                new_y = 0
                new_x = random.randint(0, SCREEN_WIDTH)
            else:
                new_x = x
            self.background_stars[i] = (new_x, new_y, speed)
        
        # Spawn enemies and powerups
        self.spawn_enemies()
        self.spawn_powerup()
        
        # Check collisions
        self.check_collisions()
    
    def draw(self, screen):
        screen.fill(BLACK)
        
        # Draw background stars
        for x, y, speed in self.background_stars:
            color = WHITE if speed == 1 else CYAN if speed == 2 else YELLOW
            pygame.draw.circle(screen, color, (x, y), speed)
        
        # Draw game objects
        self.player.draw(screen)
        
        for enemy in self.enemies:
            enemy.draw(screen)
            
        for powerup in self.powerups:
            powerup.draw(screen)
            
        for particle in self.particles:
            particle.draw(screen)
        
        # Draw UI
        score_text = self.font.render(f"Score: {self.score}", True, WHITE)
        level_text = self.font.render(f"Level: {self.level}", True, WHITE)
        screen.blit(score_text, (10, 10))
        screen.blit(level_text, (10, 50))
        
        # Draw instructions
        if not self.game_over and not self.paused:
            instructions = [
                "WASD/Arrow Keys: Move",
                "Space: Shoot",
                "P: Pause"
            ]
            for i, instruction in enumerate(instructions):
                text = self.small_font.render(instruction, True, WHITE)
                screen.blit(text, (SCREEN_WIDTH - 200, 10 + i * 25))
        
        if self.paused:
            pause_text = self.font.render("PAUSED - Press P to resume", True, WHITE)
            text_rect = pause_text.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2))
            screen.blit(pause_text, text_rect)
        
        if self.game_over:
            game_over_text = self.font.render("GAME OVER!", True, RED)
            restart_text = self.font.render("Press R to restart", True, WHITE)
            final_score = self.font.render(f"Final Score: {self.score}", True, WHITE)
            
            game_over_rect = game_over_text.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2 - 50))
            restart_rect = restart_text.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2))
            score_rect = final_score.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2 + 50))
            
            screen.blit(game_over_text, game_over_rect)
            screen.blit(restart_text, restart_rect)
            screen.blit(final_score, score_rect)
    
    def restart(self):
        self.__init__()

# Main game loop
game = Game()
running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    
    keys = pygame.key.get_pressed()
    game.update(keys)
    game.draw(screen)
    
    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
