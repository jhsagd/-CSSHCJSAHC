from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
from ursina.shaders import basic_lighting_shader
import random
import math
import time

# 初始化游戏
app = Ursina()

# 方块纹理（使用内置纹理）
TEXTURES = {
    'grass': 'textures/grass',
    'dirt': 'textures/dirt',
    'stone': 'textures/stone',
    'bedrock': 'textures/bedrock',
    'sand': 'textures/sand',
    'water': 'textures/water',
    'wood': 'textures/wood',
    'leaves': 'textures/leaves'
}

# 方块物理属性
BLOCK_PROPERTIES = {
    'grass': {'hardness': 0.6, 'drop': 'dirt'},
    'dirt': {'hardness': 0.5, 'drop': 'dirt'},
    'stone': {'hardness': 1.5, 'drop': 'stone'},
    'bedrock': {'hardness': -1, 'drop': None},  # 不可破坏
    'sand': {'hardness': 0.5, 'drop': 'sand'},
    'water': {'hardness': 1, 'drop': None},
    'wood': {'hardness': 2, 'drop': 'wood'},
    'leaves': {'hardness': 0.2, 'drop': 'leaves'}
}

# 游戏状态
current_block = 'grass'
block_types = list(TEXTURES.keys())
block_index = 0
destroy_cooldown = 0.2
last_destroy_time = 0
place_cooldown = 0.2
last_place_time = 0

# 天空盒和光照
Sky(texture='skybox', scale=1000)
directional_light = DirectionalLight(parent=scene, y=20, z=5, shadows=True, rotation=(45, -45, 45))


def generate_heightmap(x, z):
    """用正弦/余弦+随机算法生成高度图，替代Perlin噪声"""
    height = 0
    
    # 1. 大范围地形起伏（正弦函数模拟山脉）
    height += math.sin(x / 20) * 6  # X方向大波长起伏
    height += math.cos(z / 22) * 5  # Z方向大波长起伏
    
    # 2. 中等地形细节（叠加小波长正弦波）
    height += math.sin(x / 8) * 3   # X方向小波长起伏
    height += math.cos(z / 10) * 2  # Z方向小波长起伏
    
    # 3. 随机细节（模拟岩石、小土坡）
    height += random.uniform(-1.5, 1.5)
    
    # 4. 平滑处理，避免过度突兀
    height = height * 0.8 + 2  # 调整整体高度偏移
    
    return int(height)


def get_biome(x, z):
    """根据位置和高度确定生物群系（无noise版本）"""
    # 用位置计算生物群系权重
    biome_value = (math.sin(x / 50) + math.cos(z / 50)) / 2  # -1~1之间
    
    # 高度辅助判断
    height = generate_heightmap(x, z)
    
    if biome_value > 0.3 and height > 3:
        return 'desert'  # 高且干燥区域为沙漠
    elif biome_value < -0.3 or height < 1:
        return 'water'   # 低海拔或湿润区域为水域
    else:
        return 'grassland'  # 其余为草原


def generate_terrain_chunk(x_offset, z_offset, size=16):
    """生成地形区块"""
    for x in range(size):
        for z in range(size):
            world_x = x + x_offset
            world_z = z + z_offset
            
            # 获取生物群系和基础高度
            biome = get_biome(world_x, world_z)
            base_height = generate_heightmap(world_x, world_z)
            
            # 根据生物群系调整高度
            if biome == 'desert':
                base_height = max(3, base_height)  # 沙漠地形较高且平坦
            elif biome == 'water':
                base_height = max(0, base_height - 2)  # 水域地形较低
            
            # 生成地下结构
            for y in range(base_height - 5, base_height):
                if y < 0:  # 最底层为基岩
                    block_type = 'bedrock'
                elif y < base_height - 3:  # 深层为石头
                    block_type = 'stone'
                else:  # 表层根据生物群系决定
                    if biome == 'desert':
                        block_type = 'sand'
                    else:
                        block_type = 'dirt'
                
                create_block(world_x, y, world_z, block_type)
            
            # 生成地表方块
            if biome == 'desert':
                create_block(world_x, base_height, world_z, 'sand')
            elif biome == 'water':
                # 生成水和水下的沙子
                create_block(world_x, base_height, world_z, 'sand')
                create_block(world_x, base_height + 1, world_z, 'water', transparent=True)
            else:
                create_block(world_x, base_height, world_z, 'grass')
                
                # 随机生成树木
                if random.random() < 0.02 and base_height > 2:
                    generate_tree(world_x, base_height + 1, world_z)


def create_block(x, y, z, block_type, transparent=False):
    """创建单个方块"""
    if block_type not in TEXTURES:
        return
    
    # 创建方块实体
    block = Button(
        parent=scene,
        position=(x, y, z),
        model='cube',
        origin_y=0.5,
        texture=TEXTURES[block_type],
        color=color.color(0, 0, random.uniform(0.9, 1.1)),
        highlight_color=color.lime,
        scale=1,
        shader=basic_lighting_shader,
        transparent=transparent
    )
    
    # 设置碰撞体和属性
    block.collider = 'box'
    block.tag = block_type
    block.hardness = BLOCK_PROPERTIES[block_type]['hardness']
    block.drop = BLOCK_PROPERTIES[block_type]['drop']
    
    return block


def generate_tree(x, y, z):
    """生成树木"""
    # 树干高度
    trunk_height = random.randint(4, 6)
    
    # 生成树干
    for dy in range(trunk_height):
        create_block(x, y + dy, z, 'wood')
    
    # 生成树冠（3x3x3范围，球形分布）
    crown_center = y + trunk_height
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            for dz in range(-2, 3):
                if dx**2 + dy**2 + dz**2 < 5:  # 球形树冠
                    create_block(x + dx, crown_center + dy, z + dz, 'leaves')


def update():
    """每帧更新"""
    global current_block, block_index, last_destroy_time, last_place_time
    
    # 切换方块类型（数字键1-8）
    for i in range(1, len(block_types)+1):
        if held_keys[str(i)]:
            block_index = i - 1
            current_block = block_types[block_index]
    
    # 放置方块（左键）
    current_time = time.time()
    if mouse.left and current_time - last_place_time > place_cooldown:
        hit_info = raycast(camera.position, camera.forward, distance=10)
        if hit_info.hit and hit_info.entity.tag != 'player':
            # 计算新方块位置（在点击的面旁边）
            position = hit_info.entity.position + hit_info.normal
            # 确保不会放在玩家位置
            if distance(position, player.position) > 1:
                create_block(position.x, position.y, position.z, current_block)
                last_place_time = current_time
    
    # 破坏方块（右键）
    if mouse.right and current_time - last_destroy_time > destroy_cooldown:
        hit_info = raycast(camera.position, camera.forward, distance=10)
        if hit_info.hit and hit_info.entity.tag != 'player':
            # 基岩不可破坏
            if hit_info.entity.hardness == -1:
                return
                
            # 掉落物品（简化版）
            if hit_info.entity.drop:
                pass  # 可扩展物品掉落逻辑
                
            destroy(hit_info.entity)
            last_destroy_time = current_time


# 创建玩家
player = FirstPersonController()
player.gravity = 0.8
player.jump_height = 2
player.jump_duration = 0.4
player.walking_speed = 5
player.running_speed = 10
player.position = (0, 10, 0)  # 出生在高处
player.tag = 'player'

# 生成初始地形（多个区块）
chunk_size = 16
for x in range(-1, 2):
    for z in range(-1, 2):
        generate_terrain_chunk(x * chunk_size, z * chunk_size, chunk_size)

# HUD显示
block_hud = Text(
    text=f'当前方块: {current_block}',
    position=(-0.85, 0.45),
    scale=2,
    background=True,
    background_color=color.rgba(0, 0, 0, 0.5)
)

def update_hud():
    """更新HUD显示"""
    block_hud.text = f'当前方块: {current_block}\n位置: X:{int(player.x)} Y:{int(player.y)} Z:{int(player.z)}'

# 每帧更新HUD
app.update_hud = update_hud
app.run()