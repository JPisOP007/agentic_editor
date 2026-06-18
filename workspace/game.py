import pygame
import random
import math
import json
from enum import Enum
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
import noise

pygame.init()

# Constants
SCREEN_WIDTH = 1400
SCREEN_HEIGHT = 900
TILE_SIZE = 32
MAP_WIDTH = 100
MAP_HEIGHT = 100
FPS = 60

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (128, 128, 128)
DARK_GRAY = (64, 64, 64)
GREEN = (0, 255, 0)
DARK_GREEN = (0, 128, 0)
BLUE = (0, 0, 255)
LIGHT_BLUE = (173, 216, 230)
RED = (255, 0, 0)
YELLOW = (255, 255, 0)
ORANGE = (255, 165, 0)
PURPLE = (128, 0, 128)
BROWN = (139, 69, 19)
GOLD = (255, 215, 0)

class GameState(Enum):
    MENU = "menu"
    PLAYING = "playing"
    INVENTORY = "inventory"
    CHARACTER = "character"
    DIALOGUE = "dialogue"
    COMBAT = "combat"
    SHOP = "shop"
    CRAFTING = "crafting"

class TerrainType(Enum):
    GRASS = "grass"
    WATER = "water"
    MOUNTAIN = "mountain"
    FOREST = "forest"
    DESERT = "desert"
    STONE = "stone"
    CAVE = "cave"

class ItemType(Enum):
    WEAPON = "weapon"
    ARMOR = "armor"
    POTION = "potion"
    MATERIAL = "material"
    QUEST = "quest"

@dataclass
class Item:
    name: str
    type: ItemType
    value: int
    rarity: str = "common"
    stats: Dict[str, int] = None
    description: str = ""
    
    def __post_init__(self):
        if self.stats is None:
            self.stats = {}

@dataclass
class Spell:
    name: str
    damage: int
    mana_cost: int
    element: str
    description: str

class Character:
    def __init__(self, name: str, x: int, y: int, is_player: bool = False):
        self.name = name
        self.x = x
        self.y = y
        self.is_player = is_player
        
        # Base stats
        self.level = 1
        self.experience = 0
        self.experience_to_next = 100
        
        # Core attributes
        self.max_health = 100
        self.health = self.max_health
        self.max_mana = 50
        self.mana = self.max_mana
        self.strength = 10
        self.agility = 10
        self.intelligence = 10
        self.defense = 5
        
        # Combat stats
        self.attack_power = 15
        self.critical_chance = 0.05
        self.dodge_chance = 0.1
        
        # Equipment
        self.equipped_weapon = None
        self.equipped_armor = None
        self.inventory = []
        self.spells = []
        
        # Status
        self.status_effects = {}
        self.faction = "neutral"
        
        # Movement
        self.speed = 2
        self.direction = 0
        
        if is_player:
            self._setup_player()
    
    def _setup_player(self):
        # Starting equipment
        starter_sword = Item("Iron Sword", ItemType.WEAPON, 50, "common", 
                           {"attack": 10}, "A basic iron sword")
        starter_armor = Item("Leather Armor", ItemType.ARMOR, 30, "common",
                           {"defense": 5}, "Basic leather protection")
        
        self.inventory.extend([starter_sword, starter_armor])
        self.equipped_weapon = starter_sword
        self.equipped_armor = starter_armor
        
        # Starting spells
        self.spells.append(Spell("Fireball", 25, 15, "fire", "A basic fire spell"))
        self.spells.append(Spell("Heal", -20, 10, "light", "Restores health"))
    
    def move(self, dx: int, dy: int, game_map):
        new_x = max(0, min(MAP_WIDTH - 1, self.x + dx))
        new_y = max(0, min(MAP_HEIGHT - 1, self.y + dy))
        
        if game_map.is_passable(new_x, new_y):
            self.x = new_x
            self.y = new_y
            return True
        return False
    
    def gain_experience(self, amount: int):
        self.experience += amount
        while self.experience >= self.experience_to_next:
            self.level_up()
    
    def level_up(self):
        self.level += 1
        self.experience -= self.experience_to_next
        self.experience_to_next = int(self.experience_to_next * 1.5)
        
        # Stat increases
        self.max_health += 20
        self.max_mana += 10
        self.strength += 2
        self.agility += 1
        self.intelligence += 1
        self.defense += 1
        
        # Restore health and mana
        self.health = self.max_health
        self.mana = self.max_mana
    
    def take_damage(self, damage: int) -> int:
        actual_damage = max(1, damage - self.defense)
        self.health = max(0, self.health - actual_damage)
        return actual_damage
    
    def heal(self, amount: int):
        self.health = min(self.max_health, self.health + amount)
    
    def restore_mana(self, amount: int):
        self.mana = min(self.max_mana, self.mana + amount)

class GameMap:
    def __init__(self):
        self.width = MAP_WIDTH
        self.height = MAP_HEIGHT
        self.terrain = [[TerrainType.GRASS for _ in range(self.width)] for _ in range(self.height)]
        self.structures = {}  # (x, y) -> structure_type
        self.npcs = []
        self.items = []
        self.monsters = []
        
        self._generate_world()
    
    def _generate_world(self):
        # Generate terrain using Perlin noise
        scale = 0.1
        
        for y in range(self.height):
            for x in range(self.width):
                # Get noise value
                elevation = noise.pnoise2(x * scale, y * scale, octaves=4)
                moisture = noise.pnoise2(x * scale * 2, y * scale * 2, octaves=2, base=100)
                
                # Determine terrain based on elevation and moisture
                if elevation < -0.3:
                    self.terrain[y][x] = TerrainType.WATER
                elif elevation > 0.5:
                    self.terrain[y][x] = TerrainType.MOUNTAIN
                elif elevation > 0.2:
                    if moisture > 0.1:
                        self.terrain[y][x] = TerrainType.FOREST
                    else:
                        self.terrain[y][x] = TerrainType.STONE
                elif moisture < -0.2:
                    self.terrain[y][x] = TerrainType.DESERT
                else:
                    self.terrain[y][x] = TerrainType.GRASS
        
        # Add structures
        self._place_structures()
        
        # Add NPCs and monsters
        self._populate_world()
        
        # Scatter items
        self._scatter_items()
    
    def _place_structures(self):
        # Place towns, dungeons, etc.
        num_towns = 3
        num_dungeons = 5
        
        for _ in range(num_towns):
            x, y = self._find_suitable_location(TerrainType.GRASS)
            self.structures[(x, y)] = "town"
            
            # Clear area around town
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    if 0 <= x + dx < self.width and 0 <= y + dy < self.height:
                        self.terrain[y + dy][x + dx] = TerrainType.GRASS
        
        for _ in range(num_dungeons):
            x, y = self._find_suitable_location(TerrainType.MOUNTAIN)
            self.structures[(x, y)] = "dungeon"
    
    def _find_suitable_location(self, preferred_terrain: TerrainType) -> Tuple[int, int]:
        attempts = 0
        while attempts < 100:
            x = random.randint(5, self.width - 5)
            y = random.randint(5, self.height - 5)
            
            if self.terrain[y][x] == preferred_terrain:
                # Check if location is not too close to existing structures
                too_close = False
                for struct_pos in self.structures:
                    if abs(struct_pos[0] - x) < 10 or abs(struct_pos[1] - y) < 10:
                        too_close = True
                        break
                
                if not too_close:
                    return x, y
            
            attempts += 1
        
        return random.randint(10, self.width - 10), random.randint(10, self.height - 10)
    
    def _populate_world(self):
        # Add NPCs to towns
        for (x, y), structure in self.structures.items():
            if structure == "town":
                # Add merchant
                merchant = NPC(f"Merchant {random.choice(['Bob', 'Alice', 'Charlie'])}", 
                              x, y, "merchant")
                self.npcs.append(merchant)
                
                # Add quest giver
                quest_giver = NPC(f"Elder {random.choice(['Sage', 'Mystic', 'Oracle'])}", 
                                 x + 1, y, "quest_giver")
                self.npcs.append(quest_giver)
        
        # Add monsters throughout the world
        monster_types = ["Goblin", "Orc", "Skeleton", "Wolf", "Bear", "Dragon"]
        for _ in range(50):
            x = random.randint(0, self.width - 1)
            y = random.randint(0, self.height - 1)
            
            if self.is_passable(x, y) and (x, y) not in self.structures:
                monster_type = random.choice(monster_types)
                level = random.randint(1, 10)
                monster = Monster(monster_type, x, y, level)
                self.monsters.append(monster)
    
    def _scatter_items(self):
        item_templates = [
            ("Health Potion", ItemType.POTION, 25, "common", {"heal": 50}),
            ("Mana Potion", ItemType.POTION, 30, "common", {"mana": 30}),
            ("Iron Ore", ItemType.MATERIAL, 10, "common", {}),
            ("Gold Coin", ItemType.MATERIAL, 1, "common", {}),
            ("Magic Crystal", ItemType.MATERIAL, 100, "rare", {"magic": 1}),
        ]
        
        for _ in range(200):
            x = random.randint(0, self.width - 1)
            y = random.randint(0, self.height - 1)
            
            if self.is_passable(x, y):
                template = random.choice(item_templates)
                item = Item(*template)
                self.items.append((x, y, item))
    
    def is_passable(self, x: int, y: int) -> bool:
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False
        
        impassable_terrain = [TerrainType.WATER, TerrainType.MOUNTAIN]
        return self.terrain[y][x] not in impassable_terrain
    
    def get_terrain_color(self, terrain: TerrainType) -> Tuple[int, int, int]:
        colors = {
            TerrainType.GRASS: GREEN,
            TerrainType.WATER: BLUE,
            TerrainType.MOUNTAIN: GRAY,
            TerrainType.FOREST: DARK_GREEN,
            TerrainType.DESERT: YELLOW,
            TerrainType.STONE: DARK_GRAY,
            TerrainType.CAVE: BLACK
        }
        return colors.get(terrain, WHITE)

class NPC(Character):
    def __init__(self, name: str, x: int, y: int, npc_type: str):
        super().__init__(name, x, y, False)
        self.npc_type = npc_type
        self.dialogue = self._generate_dialogue()
        self.shop_inventory = []
        self.quests = []
        
        if npc_type == "merchant":
            self._setup_merchant()
        elif npc_type == "quest_giver":
            self._setup_quest_giver()
    
    def _generate_dialogue(self) -> List[str]:
        greetings = [
            "Hello there, traveler!",
            "Welcome to our humble settlement.",
            "What brings you to these parts?",
            "Safe travels, adventurer!",
        ]
        return random.sample(greetings, 2)
    
    def _setup_merchant(self):
        # Generate shop inventory
        weapons = [
            Item("Steel Sword", ItemType.WEAPON, 150, "uncommon", {"attack": 20}),
            Item("Magic Staff", ItemType.WEAPON, 200, "rare", {"attack": 15, "magic": 10}),
            Item("Silver Dagger", ItemType.WEAPON, 100, "uncommon", {"attack": 12, "speed": 5}),
        ]
        
        armor = [
            Item("Chain Mail", ItemType.ARMOR, 120, "uncommon", {"defense": 10}),
            Item("Robe of Protection", ItemType.ARMOR, 180, "rare", {"defense": 8, "magic_resist": 15}),
        ]
        
        potions = [
            Item("Health Potion", ItemType.POTION, 25, "common", {"heal": 50}),
            Item("Mana Potion", ItemType.POTION, 30, "common", {"mana": 30}),
            Item("Strength Potion", ItemType.POTION, 75, "uncommon", {"strength": 5}),
        ]
        
        self.shop_inventory = weapons + armor + potions
    
    def _setup_quest_giver(self):
        quest_templates = [
            {
                "name": "Goblin Slayer",
                "description": "Kill 5 goblins terrorizing the area",
                "objectives": {"kill_goblins": 5},
                "reward_xp": 200,
                "reward_gold": 100
            },
            {
                "name": "Treasure Hunter",
                "description": "Find the lost magical artifact",
                "objectives": {"find_artifact": 1},
                "reward_xp": 500,
                "reward_gold": 300
            }
        ]
        
        quest = random.choice(quest_templates)
        self.quests.append(quest)

class Monster(Character):
    def __init__(self, monster_type: str, x: int, y: int, level: int):
        super().__init__(monster_type, x, y, False)
        self.monster_type = monster_type
        self.level = level
        self.faction = "hostile"
        
        # Scale stats with level
        self.max_health = 30 + (level * 15)
        self.health = self.max_health
        self.attack_power = 10 + (level * 3)
        self.defense = level * 2
        self.experience_reward = level * 25
        
        # Monster-specific traits
        self._apply_monster_traits()
        
        # AI state
        self.ai_state = "patrol"
        self.target = None
        self.last_seen_player = None
        self.patrol_center = (x, y)
        self.patrol_radius = 5
    
    def _apply_monster_traits(self):
        traits = {
            "Goblin": {"speed": 3, "attack_bonus": 0, "health_mod": 0.8},
            "Orc": {"speed": 1, "attack_bonus": 5, "health_mod": 1.2},
            "Skeleton": {"speed": 2, "attack_bonus": 2, "health_mod": 0.7},
            "Wolf": {"speed": 4, "attack_bonus": 3, "health_mod": 0.9},
            "Bear": {"speed": 1, "attack_bonus": 8, "health_mod": 1.5},
            "Dragon": {"speed": 2, "attack_bonus": 15, "health_mod": 2.0},
        }
        
        if self.monster_type in traits:
            trait = traits[self.monster_type]
            self.speed = trait["speed"]
            self.attack_power += trait["attack_bonus"]
            self.max_health = int(self.max_health * trait["health_mod"])
            self.health = self.max_health
    
    def update_ai(self, player: Character, game_map):
        distance_to_player = abs(self.x - player.x) + abs(self.y - player.y)
        
        if distance_to_player <= 8:  # Detection range
            self.ai_state = "chase"
            self.target = player
            self.last_seen_player = (player.x, player.y)
        elif self.ai_state == "chase" and distance_to_player > 15:
            self.ai_state = "return"
        
        if self.ai_state == "patrol":
            self._patrol_behavior(game_map)
        elif self.ai_state == "chase":
            self._chase_behavior(game_map)
        elif self.ai_state == "return":
            self._return_behavior(game_map)
    
    def _patrol_behavior(self, game_map):
        # Random movement within patrol radius
        if random.random() < 0.3:  # 30% chance to move
            dx = random.randint(-1, 1)
            dy = random.randint(-1, 1)
            
            new_x = self.x + dx
            new_y = self.y + dy
            
            # Stay within patrol radius
            center_dist = abs(new_x - self.patrol_center[0]) + abs(new_y - self.patrol_center[1])
            if center_dist <= self.patrol_radius:
                self.move(dx, dy, game_map)
    
    def _chase_behavior(self, game_map):
        if self.target:
            dx = 0
            dy = 0
            
            if self.target.x > self.x:
                dx = 1
            elif self.target.x < self.x:
                dx = -1
            
            if self.target.y > self.y:
                dy = 1
            elif self.target.y < self.y:
                dy = -1
            
            self.move(dx, dy, game_map)
    
    def _return_behavior(self, game_map):
        dx = 0
        dy = 0
        
        if self.patrol_center[0] > self.x:
            dx = 1
        elif self.patrol_center[0] < self.x:
            dx = -1
        
        if self.patrol_center[1] > self.y:
            dy = 1
        elif self.patrol_center[1] < self.y:
            dy = -1
        
        if self.move(dx, dy, game_map):
            # Check if back to patrol center
            if abs(self.x - self.patrol_center[0]) + abs(self.y - self.patrol_center[1]) <= 2:
                self.ai_state = "patrol"

class CombatSystem:
    def __init__(self):
        self.in_combat = False
        self.participants = []
        self.current_turn = 0
        self.combat_log = []
        self.turn_order = []
    
    def start_combat(self, player: Character, monster: Monster):
        self.in_combat = True
        self.participants = [player, monster]
        self.current_turn = 0
        self.combat_log = []
        
        # Determine turn order based on agility
        self.turn_order = sorted(self.participants, key=lambda x: x.agility, reverse=True)
        
        self.log(f"Combat begins! {player.name} vs {monster.name}")
    
    def process_turn(self, action: str, target=None, spell=None):
        if not self.in_combat:
            return
        
        current_actor = self.turn_order[self.current_turn]
        
        if action == "attack":
            self._process_attack(current_actor, target)
        elif action == "cast_spell":
            self._process_spell(current_actor, spell, target)
        elif action == "defend":
            self._process_defend(current_actor)
        elif action == "flee":
            if self._process_flee(current_actor):
                return
        
        self._next_turn()
    
    def _process_attack(self, attacker: Character, target: Character):
        if target is None:
            target = self._get_enemy(attacker)
        
        # Calculate hit chance
        hit_chance = 0.8 + (attacker.agility - target.agility) * 0.01
        hit_chance = max(0.1, min(0.95, hit_chance))
        
        if random.random() < hit_chance:
            # Calculate damage
            base_damage = attacker.attack_power
            if attacker.equipped_weapon:
                base_damage += attacker.equipped_weapon.stats.get("attack", 0)
            
            # Critical hit check
            critical = random.random() < attacker.critical_chance
            if critical:
                base_damage *= 2
                self.log(f"Critical hit!")
            
            damage_dealt = target.take_damage(base_damage)
            self.log(f"{attacker.name} attacks {target.name} for {damage_dealt} damage!")
            
            if target.health <= 0:
                self.log(f"{target.name} has been defeated!")
                self._end_combat(attacker)
        else:
            self.log(f"{attacker.name}'s attack misses {target.name}!")
    
    def _process_spell(self, caster: Character, spell: Spell, target: Character):
        if caster.mana < spell.mana_cost:
            self.log(f"{caster.name} doesn't have enough mana!")
            return
        
        caster.mana -= spell.mana_cost
        
        if spell.damage > 0:  # Offensive spell
            if target is None:
                target = self._get_enemy(caster)
            
            damage = spell.damage + (caster.intelligence // 2)
            damage_dealt = target.take_damage(damage)
            self.log(f"{caster.name} casts {spell.name} on {target.name} for {damage_dealt} damage!")
            
            if target.health <= 0:
                self.log(f"{target.name} has been defeated!")
                self._end_combat(caster)
        else:  # Healing spell
            heal_amount = abs(spell.damage) + (caster.intelligence // 3)
            caster.heal(heal_amount)
            self.log(f"{caster.name} casts {spell.name} and heals for {heal_amount}!")
    
    def _process_defend(self, defender: Character):
        # Temporarily increase defense
        defender.defense += 5
        self.log(f"{defender.name} takes a defensive stance!")
    
    def _process_flee(self, runner: Character) -> bool:
        if runner.is_player:
            flee_chance = 0.7  # Player has good chance to flee
        else:
            flee_chance = 0.3  # Monsters less likely to flee
        
        if random.random() < flee_chance:
            self.log(f"{runner.name} flees from combat!")
            self.end_combat()
            return True
        else:
            self.log(f"{runner.name} failed to flee!")
            return False
    
    def _get_enemy(self, character: Character) -> Character:
        for participant in self.participants:
            if participant != character:
                return participant
        return None
    
    def _next_turn(self):
        self.current_turn = (self.current_turn + 1) % len(self.participants)
        
        # Reset temporary effects
        for participant in self.participants:
            if hasattr(participant, '_temp_defense_boost'):
                participant.defense -= 5
                delattr(participant, '_temp_defense_boost')
    
    def _end_combat(self, winner: Character):
        self.log(f"{winner.name} wins the combat!")
        
        # Award experience and loot if player wins
        if winner.is_player:
            loser = self._get_enemy(winner)
            if hasattr(loser, 'experience_reward'):
                winner.gain_experience(loser.experience_reward)
                self.log(f"{winner.name} gains {loser.experience_reward} experience!")
        
        self.end_combat()
    
    def log(self, message: str):
        self.combat_log.append(message)
        if len(self.combat_log) > 10:
            self.combat_log.pop(0)
    
    def end_combat(self):
        self.in_combat = False
        self.participants = []
        self.combat_log = []

class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Mystic Realms - Complex RPG")
        self.clock = pygame.time.Clock()
        
        # Game state
        self.state = GameState.MENU
        self.running = True
        
        # Initialize systems
        self.game_map = GameMap()
        self.player = Character("Hero", MAP_WIDTH // 2, MAP_HEIGHT // 2, True)
        self.combat_system = CombatSystem()
        
        # UI
        self.font = pygame.font.Font(None, 24)
        self.large_font = pygame.font.Font(None, 36)
        self.small_font = pygame.font.Font(None, 18)
        
        # Camera
        self.camera_x = 0
        self.camera_y = 0
        
        # UI states
        self.selected_item = 0
        self.selected_spell = 0
        self.dialogue_index = 0
        self.current_npc = None
        self.current_shop = None
        
        # Game time
        self.game_time = 0
        self.day_cycle = 0  # 0-1000, represents time of day
    
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            
            elif event.type == pygame.KEYDOWN:
                if self.state == GameState.MENU:
                    self._handle_menu_input(event.key)
                elif self.state == GameState.PLAYING:
                    self._handle_playing_input(event.key)
                elif self.state == GameState.INVENTORY:
                    self._handle_inventory_input(event.key)
                elif self.state == GameState.CHARACTER:
                    self._handle_character_input(event.key)
                elif self.state == GameState.DIALOGUE:
                    self._handle_dialogue_input(event.key)
                elif self.state == GameState.COMBAT:
                    self._handle_combat_input(event.key)
    
    def _handle_menu_input(self, key):
        if key == pygame.K_RETURN:
            self.state = GameState.PLAYING
    
    def _handle_playing_input(self, key):
        if key == pygame.K_UP or key == pygame.K_w:
            self.player.move(0, -1, self.game_map)
        elif key == pygame.K_DOWN or key == pygame.K_s:
            self.player.move(0, 1, self.game_map)
        elif key == pygame.K_LEFT or key == pygame.K_a:
            self.player.move(-1, 0, self.game_map)
        elif key == pygame.K_RIGHT or key == pygame.K_d:
            self.player.move(1, 0, self.game_map)
        elif key == pygame.K_i:
            self.state = GameState.INVENTORY
        elif key == pygame.K_c:
            self.state = GameState.CHARACTER
        elif key == pygame.K_SPACE:
            self._interact()
    
    def _handle_inventory_input(self, key):
        if key == pygame.K_ESCAPE or key == pygame.K_i:
            self.state = GameState.PLAYING
        elif key == pygame.K_UP:
            self.selected_item = max(0, self.selected_item - 1)
        elif key == pygame.K_DOWN:
            self.selected_item = min(len(self.player.inventory) - 1, self.selected_item + 1)
        elif key == pygame.K_RETURN:
            self._use_item(self.selected_item)
    
    def _handle_character_input(self, key):
        if key == pygame.K_ESCAPE or key == pygame.K_c:
            self.state = GameState.PLAYING
    
    def _handle_dialogue_input(self, key):
        if key == pygame.K_RETURN or key == pygame.K_SPACE:
            self.dialogue_index += 1
            if self.current_npc and self.dialogue_index >= len(self.current_npc.dialogue):
                self.state = GameState.PLAYING
                self.current_npc = None
                self.dialogue_index = 0
    
    def _handle_combat_input(self, key):
        if not self.combat_system.in_combat:
            self.state = GameState.PLAYING
            return
        
        current_actor = self.combat_system.turn_order[self.combat_system.current_turn]
        
        if current_actor.is_player:
            if key == pygame.K_1:  # Attack
                self.combat_system.process_turn("attack")
            elif key == pygame.K_2:  # Cast spell
                if self.player.spells:
                    spell = self.player.spells[self.selected_spell]
                    self.combat_system.process_turn("cast_spell", spell=spell)
            elif key == pygame.K_3:  # Defend
                self.combat_system.process_turn("defend")
            elif key == pygame.K_4:  # Flee
                self.combat_system.process_turn("flee")
            elif key == pygame.K_UP and self.player.spells:
                self.selected_spell = max(0, self.selected_spell - 1)
            elif key == pygame.K_DOWN and self.player.spells:
                self.selected_spell = min(len(self.player.spells) - 1, self.selected_spell + 1)
    
    def _interact(self):
        # Check for NPCs
        for npc in self.game_map.npcs:
            if abs(npc.x - self.player.x) <= 1 and abs(npc.y - self.player.y) <= 1:
                self.current_npc = npc
                self.dialogue_index = 0
                if npc.npc_type == "merchant":
                    self.current_shop = npc
                    self.state = GameState.SHOP
                else:
                    self.state = GameState.DIALOGUE
                return
        
        # Check for items
        for i, (x, y, item) in enumerate(self.game_map.items):
            if x == self.player.x and y == self.player.y:
                self.player.inventory.append(item)
                self.game_map.items.pop(i)
                print(f"Picked up {item.name}!")
                return
        
        # Check for monsters (initiate combat)
        for monster in self.game_map.monsters:
            if abs(monster.x - self.player.x) <= 1 and abs(monster.y - self.player.y) <= 1:
                self.combat_system.start_combat(self.player, monster)
                self.state = GameState.COMBAT
                return
    
    def _use_item(self, index: int):
        if 0 <= index < len(self.player.inventory):
            item = self.player.inventory[index]
            
            if item.type == ItemType.POTION:
                if "heal" in item.stats:
                    self.player.heal(item.stats["heal"])
                    print(f"Used {item.name} - Healed {item.stats['heal']} HP!")
                if "mana" in item.stats:
                    self.player.restore_mana(item.stats["mana"])
                    print(f"Used {item.name} - Restored {item.stats['mana']} MP!")
                
                self.player.inventory.pop(index)
                if self.selected_item >= len(self.player.inventory):
                    self.selected_item = max(0, len(self.player.inventory) - 1)
            
            elif item.type == ItemType.WEAPON:
                if self.player.equipped_weapon:
                    self.player.inventory.append(self.player.equipped_weapon)
                self.player.equipped_weapon = item
                self.player.inventory.pop(index)
                print(f"Equipped {item.name}!")
            
            elif item.type == ItemType.ARMOR:
                if self.player.equipped_armor:
                    self.player.inventory.append(self.player.equipped_armor)
                self.player.equipped_armor = item
                self.player.inventory.pop(index)
                print(f"Equipped {item.name}!")
    
    def update(self):
        self.game_time += 1
        self.day_cycle = (self.day_cycle + 1) % 1000
        
        # Update camera to follow player
        self._update_camera()
        
        if self.state == GameState.PLAYING:
            # Update monsters AI
            for monster in self.game_map.monsters[:]:
                if monster.health <= 0:
                    self.game_map.monsters.remove(monster)
                    continue
                
                monster.update_ai(self.player, self.game_map)
                
                # Check for combat initiation
                if (abs(monster.x - self.player.x) <= 1 and 
                    abs(monster.y - self.player.y) <= 1 and
                    monster.ai_state == "chase"):
                    self.combat_system.start_combat(self.player, monster)
                    self.state = GameState.COMBAT
        
        elif self.state == GameState.COMBAT:
            if not self.combat_system.in_combat:
                self.state = GameState.PLAYING
            else:
                # Handle AI turns
                current_actor = self.combat_system.turn_order[self.combat_system.current_turn]
                if not current_actor.is_player and current_actor.health > 0:
                    # Simple AI - just attack
                    self.combat_system.process_turn("attack")
    
    def _update_camera(self):
        # Center camera on player
        screen_tiles_x = SCREEN_WIDTH // TILE_SIZE
        screen_tiles_y = SCREEN_HEIGHT // TILE_SIZE
        
        self.camera_x = self.player.x - screen_tiles_x // 2
        self.camera_y = self.player.y - screen_tiles_y // 2
        
        # Keep camera in bounds
        self.camera_x = max(0, min(self.camera_x, MAP_WIDTH - screen_tiles_x))
        self.camera_y = max(0, min(self.camera_y, MAP_HEIGHT - screen_tiles_y))
    
    def draw(self):
        self.screen.fill(BLACK)
        
        if self.state == GameState.MENU:
            self._draw_menu()
        elif self.state == GameState.PLAYING:
            self._draw_world()
            self._draw_hud()
        elif self.state == GameState.INVENTORY:
            self._draw_world()
            self._draw_inventory()
        elif self.state == GameState.CHARACTER:
            self._draw_world()
            self._draw_character_sheet()
        elif self.state == GameState.DIALOGUE:
            self._draw_world()
            self._draw_dialogue()
        elif self.state == GameState.COMBAT:
            self._draw_world()
            self._draw_combat_ui()
        elif self.state == GameState.SHOP:
            self._draw_world()
            self._draw_shop()
        
        pygame.display.flip()
    
    def _draw_menu(self):
        title = self.large_font.render("MYSTIC REALMS", True, GOLD)
        subtitle = self.font.render("A Complex RPG Adventure", True, WHITE)
        start_text = self.font.render("Press ENTER to Start", True, GREEN)
        
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2 - 100))
        subtitle_rect = subtitle.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2 - 50))
        start_rect = start_text.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2 + 50))
        
        self.screen.blit(title, title_rect)
        self.screen.blit(subtitle, subtitle_rect)
        self.screen.blit(start_text, start_rect)
        
        # Draw some decorative elements
        for i in range(20):
            x = random.randint(0, SCREEN_WIDTH)
            y = random.randint(0, SCREEN_HEIGHT)
            color = random.choice([YELLOW, GOLD, ORANGE])
            pygame.draw.circle(self.screen, color, (x, y), random.randint(1, 3))
    
    def _draw_world(self):
        screen_tiles_x = SCREEN_WIDTH // TILE_SIZE
        screen_tiles_y = SCREEN_HEIGHT // TILE_SIZE
        
        # Draw terrain
        for y in range(max(0, self.camera_y), min(MAP_HEIGHT, self.camera_y + screen_tiles_y + 1)):
            for x in range(max(0, self.camera_x), min(MAP_WIDTH, self.camera_x + screen_tiles_x + 1)):
                screen_x = (x - self.camera_x) * TILE_SIZE
                screen_y = (y - self.camera_y) * TILE_SIZE
                
                color = self.game_map.get_terrain_color(self.game_map.terrain[y][x])
                pygame.draw.rect(self.screen, color, (screen_x, screen_y, TILE_SIZE, TILE_SIZE))
        
        # Draw structures
        for (x, y), structure in self.game_map.structures.items():
            if (self.camera_x <= x <= self.camera_x + screen_tiles_x and
                self.camera_y <= y <= self.camera_y + screen_tiles_y):
                screen_x = (x - self.camera_x) * TILE_SIZE
                screen_y = (y - self.camera_y) * TILE_SIZE
                
                if structure == "town":
                    pygame.draw.rect(self.screen, BROWN, (screen_x, screen_y, TILE_SIZE, TILE_SIZE))
                elif structure == "dungeon":
                    pygame.draw.rect(self.screen, BLACK, (screen_x, screen_y, TILE_SIZE, TILE_SIZE))
        
        # Draw items
        for x, y, item in self.game_map.items:
            if (self.camera_x <= x <= self.camera_x + screen_tiles_x and
                self.camera_y <= y <= self.camera_y + screen_tiles_y):
                screen_x = (x - self.camera_x) * TILE_SIZE + TILE_SIZE//4
                screen_y = (y - self.camera_y) * TILE_SIZE + TILE_SIZE//4
                
                color = YELLOW if item.type == ItemType.MATERIAL else PURPLE
                pygame.draw.circle(self.screen, color, (screen_x + TILE_SIZE//4, screen_y + TILE_SIZE//4), 4)
        
        # Draw NPCs
        for npc in self.game_map.npcs:
            if (self.camera_x <= npc.x <= self.camera_x + screen_tiles_x and
                self.camera_y <= npc.y <= self.camera_y + screen_tiles_y):
                screen_x = (npc.x - self.camera_x) * TILE_SIZE
                screen_y = (npc.y - self.camera_y) * TILE_SIZE
                
                color = BLUE if npc.npc_type == "merchant" else GREEN
                pygame.draw.circle(self.screen, color, (screen_x + TILE_SIZE//2, screen_y + TILE_SIZE//2), TILE_SIZE//3)
        
        # Draw monsters
        for monster in self.game_map.monsters:
            if (self.camera_x <= monster.x <= self.camera_x + screen_tiles_x and
                self.camera_y <= monster.y <= self.camera_y + screen_tiles_y):
                screen_x = (monster.x - self.camera_x) * TILE_SIZE
                screen_y = (monster.y - self.camera_y) * TILE_SIZE
                
                color = RED if monster.ai_state == "chase" else ORANGE
                pygame.draw.circle(self.screen, color, (screen_x + TILE_SIZE//2, screen_y + TILE_SIZE//2), TILE_SIZE//3)
                
                # Draw health bar
                if monster.health < monster.max_health:
                    bar_width = TILE_SIZE
                    bar_height = 4
                    health_ratio = monster.health / monster.max_health
                    pygame.draw.rect(self.screen, RED, (screen_x, screen_y - 8, bar_width, bar_height))
                    pygame.draw.rect(self.screen, GREEN, (screen_x, screen_y - 8, bar_width * health_ratio, bar_height))
        
        # Draw player
        screen_x = (self.player.x - self.camera_x) * TILE_SIZE
        screen_y = (self.player.y - self.camera_y) * TILE_SIZE
        pygame.draw.circle(self.screen, WHITE, (screen_x + TILE_SIZE//2, screen_y + TILE_SIZE//2), TILE_SIZE//2 - 2)
        
        # Draw day/night overlay
        time_of_day = self.day_cycle / 1000.0
        if time_of_day > 0.7 or time_of_day < 0.3:  # Night time
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            overlay.set_alpha(100)
            overlay.fill((0, 0, 100))  # Dark blue tint
            self.screen.blit(overlay, (0, 0))
    
    def _draw_hud(self):
        # Health bar
        health_ratio = self.player.health / self.player.max_health
        pygame.draw.rect(self.screen, RED, (10, 10, 200, 20))
        pygame.draw.rect(self.screen, GREEN, (10, 10, 200 * health_ratio, 20))
        
        health_text = self.font.render(f"HP: {self.player.health}/{self.player.max_health}", True, WHITE)
        self.screen.blit(health_text, (10, 35))
        
        # Mana bar
        mana_ratio = self.player.mana / self.player.max_mana
        pygame.draw.rect(self.screen, DARK_GRAY, (10, 60, 200, 20))
        pygame.draw.rect(self.screen, BLUE, (10, 60, 200 * mana_ratio, 20))
        
        mana_text = self.font.render(f"MP: {self.player.mana}/{self.player.max_mana}", True, WHITE)
        self.screen.blit(mana_text, (10, 85))
        
        # Experience bar
        exp_ratio = self.player.experience / self.player.experience_to_next
        pygame.draw.rect(self.screen, DARK_GRAY, (10, 110, 200, 20))
        pygame.draw.rect(self.screen, YELLOW, (10, 110, 200 * exp_ratio, 20))
        
        exp_text = self.font.render(f"Level {self.player.level} - XP: {self.player.experience}/{self.player.experience_to_next}", True, WHITE)
        self.screen.blit(exp_text, (10, 135))
        
        # Mini-map
        minimap_size = 150
        minimap_scale = 5
        minimap_x = SCREEN_WIDTH - minimap_size - 10
        minimap_y = 10
        
        pygame.draw.rect(self.screen, BLACK, (minimap_x, minimap_y, minimap_size, minimap_size))
        pygame.draw.rect(self.screen, WHITE, (minimap_x, minimap_y, minimap_size, minimap_size), 2)
        
        # Draw minimap terrain
        for y in range(max(0, self.player.y - 15), min(MAP_HEIGHT, self.player.y + 16)):
            for x in range(max(0, self.player.x - 15), min(MAP_WIDTH, self.player.x + 16)):
                pixel_x = minimap_x + (x - (self.player.x - 15)) * minimap_scale
                pixel_y = minimap_y + (y - (self.player.y - 15)) * minimap_scale
                
                if 0 <= pixel_x < minimap_x + minimap_size and 0 <= pixel_y < minimap_y + minimap_size:
                    color = self.game_map.get_terrain_color(self.game_map.terrain[y][x])
                    pygame.draw.rect(self.screen, color, (pixel_x, pixel_y, minimap_scale, minimap_scale))
        
        # Draw player on minimap
        player_minimap_x = minimap_x + 15 * minimap_scale
        player_minimap_y = minimap_y + 15 * minimap_scale
        pygame.draw.circle(self.screen, WHITE, (player_minimap_x, player_minimap_y), 3)
        
        # Instructions
        instructions = [
            "WASD/Arrows: Move",
            "Space: Interact",
            "I: Inventory",
            "C: Character"
        ]
        
        for i, instruction in enumerate(instructions):
            text = self.small_font.render(instruction, True, WHITE)
            self.screen.blit(text, (SCREEN_WIDTH - 150, SCREEN_HEIGHT - 100 + i * 20))
    
    def _draw_inventory(self):
        # Semi-transparent overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.set_alpha(128)
        overlay.fill(BLACK)
        self.screen.blit(overlay, (0, 0))
        
        # Inventory window
        inv_width = 600
        inv_height = 400
        inv_x = (SCREEN_WIDTH - inv_width) // 2
        inv_y = (SCREEN_HEIGHT - inv_height) // 2
        
        pygame.draw.rect(self.screen, DARK_GRAY, (inv_x, inv_y, inv_width, inv_height))
        pygame.draw.rect(self.screen, WHITE, (inv_x, inv_y, inv_width, inv_height), 3)
        
        # Title
        title = self.font.render("INVENTORY", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, inv_y + 30))
        self.screen.blit(title, title_rect)
        
        # Items
        item_y = inv_y + 60
        for i, item in enumerate(self.player.inventory):
            color = YELLOW if i == self.selected_item else WHITE
            item_text = self.font.render(f"{item.name} - {item.description}", True, color)
            self.screen.blit(item_text, (inv_x + 20, item_y + i * 30))
            
            # Show stats
            if item.stats:
                stats_text = ", ".join([f"{k}: +{v}" for k, v in item.stats.items()])
                stats_surface = self.small_font.render(f"({stats_text})", True, GREEN)
                self.screen.blit(stats_surface, (inv_x + 300, item_y + i * 30 + 5))
        
        # Instructions
        inst_text = self.small_font.render("Up/Down: Select, Enter: Use, I/Esc: Close", True, WHITE)
        self.screen.blit(inst_text, (inv_x + 20, inv_y + inv_height - 30))
    
    def _draw_character_sheet(self):
        # Semi-transparent overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.set_alpha(128)
        overlay.fill(BLACK)
        self.screen.blit(overlay, (0, 0))
        
        # Character window
        char_width = 500
        char_height = 500
        char_x = (SCREEN_WIDTH - char_width) // 2
        char_y = (SCREEN_HEIGHT - char_height) // 2
        
        pygame.draw.rect(self.screen, DARK_GRAY, (char_x, char_y, char_width, char_height))
        pygame.draw.rect(self.screen, WHITE, (char_x, char_y, char_width, char_height), 3)
        
        # Title
        title = self.font.render(f"CHARACTER - {self.player.name}", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, char_y + 30))
        self.screen.blit(title, title_rect)
        
        # Stats
        stats_y = char_y + 70
        stats = [
            f"Level: {self.player.level}",
            f"Health: {self.player.health}/{self.player.max_health}",
            f"Mana: {self.player.mana}/{self.player.max_mana}",
            f"Strength: {self.player.strength}",
            f"Agility: {self.player.agility}",
            f"Intelligence: {self.player.intelligence}",
            f"Defense: {self.player.defense}",
            f"Attack Power: {self.player.attack_power}",
        ]
        
        for i, stat in enumerate(stats):
            stat_text = self.font.render(stat, True, WHITE)
            self.screen.blit(stat_text, (char_x + 30, stats_y + i * 30))
        
        # Equipment
        equip_y = stats_y + len(stats) * 30 + 30
        equip_title = self.font.render("EQUIPMENT", True, YELLOW)
        self.screen.blit(equip_title, (char_x + 30, equip_y))
        
        weapon_text = f"Weapon: {self.player.equipped_weapon.name if self.player.equipped_weapon else 'None'}"
        armor_text = f"Armor: {self.player.equipped_armor.name if self.player.equipped_armor else 'None'}"
        
        weapon_surface = self.font.render(weapon_text, True, WHITE)
        armor_surface = self.font.render(armor_text, True, WHITE)
        
        self.screen.blit(weapon_surface, (char_x + 30, equip_y + 30))
        self.screen.blit(armor_surface, (char_x + 30, equip_y + 60))
        
        # Spells
        spell_y = equip_y + 120
        spell_title = self.font.render("SPELLS", True, PURPLE)
        self.screen.blit(spell_title, (char_x + 30, spell_y))
        
        for i, spell in enumerate(self.player.spells):
            spell_text = f"{spell.name} - {spell.damage} dmg, {spell.mana_cost} MP"
            spell_surface = self.small_font.render(spell_text, True, WHITE)
            self.screen.blit(spell_surface, (char_x + 30, spell_y + 30 + i * 25))
        
        # Instructions
        inst_text = self.small_font.render("C/Esc: Close", True, WHITE)
        self.screen.blit(inst_text, (char_x + 30, char_y + char_height - 30))
    
    def _draw_dialogue(self):
        if not self.current_npc or self.dialogue_index >= len(self.current_npc.dialogue):
            return
        
        # Dialogue box
        box_height = 150
        box_y = SCREEN_HEIGHT - box_height - 20
        
        pygame.draw.rect(self.screen, BLACK, (20, box_y, SCREEN_WIDTH - 40, box_height))
        pygame.draw.rect(self.screen, WHITE, (20, box_y, SCREEN_WIDTH - 40, box_height), 3)
        
        # NPC name
        name_text = self.font.render(self.current_npc.name, True, YELLOW)
        self.screen.blit(name_text, (40, box_y + 20))
        
        # Dialogue text
        dialogue = self.current_npc.dialogue[self.dialogue_index]
        dialogue_surface = self.font.render(dialogue, True, WHITE)
        self.screen.blit(dialogue_surface, (40, box_y + 60))
        
        # Continue prompt
        continue_text = self.small_font.render("Press SPACE to continue...", True, GRAY)
        self.screen.blit(continue_text, (40, box_y + box_height - 40))
    
    def _draw_combat_ui(self):
        if not self.combat_system.in_combat:
            return
        
        # Combat log
        log_height = 200
        log_y = SCREEN_HEIGHT - log_height - 20
        
        pygame.draw.rect(self.screen, BLACK, (20, log_y, 400, log_height))
        pygame.draw.rect(self.screen, RED, (20, log_y, 400, log_height), 3)
        
        for i, message in enumerate(self.combat_system.combat_log[-8:]):
            log_surface = self.small_font.render(message, True, WHITE)
            self.screen.blit(log_surface, (30, log_y + 10 + i * 22))
        
        # Combat options
        current_actor = self.combat_system.turn_order[self.combat_system.current_turn]
        if current_actor.is_player:
            options_x = SCREEN_WIDTH - 300
            options_y = SCREEN_HEIGHT - 200
            
            pygame.draw.rect(self.screen, DARK_GRAY, (options_x, options_y, 280, 180))
            pygame.draw.rect(self.screen, WHITE, (options_x, options_y, 280, 180), 2)
            
            options = [
                "1. Attack",
                "2. Cast Spell",
                "3. Defend", 
                "4. Flee"
            ]
            
            for i, option in enumerate(options):
                option_surface = self.font.render(option, True, WHITE)
                self.screen.blit(option_surface, (options_x + 10, options_y + 10 + i * 30))
            
            # Show available spells
            if self.player.spells:
                spell_text = f"Selected Spell: {self.player.spells[self.selected_spell].name}"
                spell_surface = self.small_font.render(spell_text, True, YELLOW)
                self.screen.blit(spell_surface, (options_x + 10, options_y + 140))
        
        # Show participant health
        for i, participant in enumerate(self.combat_system.participants):
            health_y = 50 + i * 80
            name_surface = self.font.render(participant.name, True, WHITE)
            self.screen.blit(name_surface, (SCREEN_WIDTH - 250, health_y))
            
            # Health bar
            health_ratio = participant.health / participant.max_health
            pygame.draw.rect(self.screen, RED, (SCREEN_WIDTH - 250, health_y + 25, 200, 20))
            pygame.draw.rect(self.screen, GREEN, (SCREEN_WIDTH - 250, health_y + 25, 200 * health_ratio, 20))
            
            health_text = self.small_font.render(f"{participant.health}/{participant.max_health}", True, WHITE)
            self.screen.blit(health_text, (SCREEN_WIDTH - 200, health_y + 50))
    
    def _draw_shop(self):
        if not self.current_shop:
            return
        
        # Semi-transparent overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.set_alpha(128)
        overlay.fill(BLACK)
        self.screen.blit(overlay, (0, 0))
        
        # Shop window
        shop_width = 700
        shop_height = 500
        shop_x = (SCREEN_WIDTH - shop_width) // 2
        shop_y = (SCREEN_HEIGHT - shop_height) // 2
        
        pygame.draw.rect(self.screen, DARK_GRAY, (shop_x, shop_y, shop_width, shop_height))
        pygame.draw.rect(self.screen, GOLD, (shop_x, shop_y, shop_width, shop_height), 3)
        
        # Title
        title = self.font.render(f"{self.current_shop.name}'s Shop", True, GOLD)
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, shop_y + 30))
        self.screen.blit(title, title_rect)
        
        # Shop items
        item_y = shop_y + 70
        for i, item in enumerate(self.current_shop.shop_inventory):
            item_text = f"{item.name} - {item.value} gold"
            item_surface = self.font.render(item_text, True, WHITE)
            self.screen.blit(item_surface, (shop_x + 30, item_y + i * 35))
            
            # Description
            desc_surface = self.small_font.render(item.description, True, GRAY)
            self.screen.blit(desc_surface, (shop_x + 30, item_y + i * 35 + 20))
        
        # Instructions
        inst_text = self.small_font.render("Esc: Close Shop", True, WHITE)
        self.screen.blit(inst_text, (shop_x + 30, shop_y + shop_height - 40))
    
    def run(self):
        while self.running:
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(FPS)
        
        pygame.quit()

# Initialize and run the game
if __name__ == "__main__":
    try:
        game = Game()
        game.run()
    except Exception as e:
        print(f"Error running game: {e}")
        pygame.quit()