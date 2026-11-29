#!/usr/bin/env python3
"""
Standalone slideshow display service
Runs independently of the web server
"""
import pygame
import requests
import time
import os
from io import BytesIO
from PIL import Image

WEB_URL = 'http://127.0.0.1:5000'
CHECK_INTERVAL = 5

class SlideshowDisplay:
    def __init__(self):
        pygame.init()
        pygame.mouse.set_visible(False)
        self.screen = None
        self.current_resolution = None
        self.current_rotation = 0
        self.images = []
        self.current_index = 0
        self.last_check = 0
        self.last_image_change = 0
        self.current_duration = 10
        self.managed_revision = None
        self.acknowledged = None
        self.preloaded_image = None
        
    def init_display(self, resolution, rotation):
        width, height = map(int, resolution.split('x'))
        
        if rotation in [90, 270]:
            width, height = height, width
            
        if self.screen is None or resolution != self.current_resolution or rotation != self.current_rotation:
            if self.screen:
                pygame.display.quit()
            
            flags = pygame.FULLSCREEN | pygame.DOUBLEBUF
            
            try:
                self.screen = pygame.display.set_mode((width, height), flags)
            except:
                self.screen = pygame.display.set_mode((width, height))
            
            self.current_resolution = resolution
            self.current_rotation = rotation
            pygame.mouse.set_visible(False)
    
    def load_image(self, image_data):
        try:
            if image_data['url'].startswith('http'):
                response = requests.get(image_data['url'], timeout=10)
                img = Image.open(BytesIO(response.content))
            else:
                path = image_data['url'].lstrip('/')
                if path.startswith(('uploads/', 'managed/media/')):
                    data_dir = os.environ.get('LOBBY_DATA_DIR', '/opt/lobby-display')
                    path = os.path.join(data_dir, path)
                img = Image.open(path)
            
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            if self.current_rotation == 90:
                img = img.transpose(Image.ROTATE_270)
            elif self.current_rotation == 180:
                img = img.transpose(Image.ROTATE_180)
            elif self.current_rotation == 270:
                img = img.transpose(Image.ROTATE_90)
            
            screen_w, screen_h = self.screen.get_size()
            img_w, img_h = img.size
            
            scale = min(screen_w/img_w, screen_h/img_h)
            new_w = max(1, int(img_w * scale))
            new_h = max(1, int(img_h * scale))
            
            img = img.resize((new_w, new_h), getattr(Image, 'Resampling', Image).LANCZOS)
            
            py_image = pygame.image.fromstring(img.tobytes(), img.size, img.mode)
            x = (screen_w - new_w) // 2
            y = (screen_h - new_h) // 2
            
            return py_image, (x, y)
            
        except Exception as e:
            print(f"Error loading image: {e}")
            return None, (0, 0)
    
    def fetch_data(self):
        try:
            response = requests.get(WEB_URL + '/api/slideshow-data', timeout=2)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            print(f"API error: {e}")
        return None

    def refresh_playlist(self):
        data = self.fetch_data()
        if not data:
            return
        settings = data['settings']
        display_changed = (settings['resolution'] != self.current_resolution
                           or settings['rotation'] != self.current_rotation)
        self.init_display(settings['resolution'], settings['rotation'])
        images = data['images']
        revision = data.get('managed')
        if display_changed or images != self.images or revision != self.managed_revision:
            first_image, position = self.load_image(images[0]) if images else (None, (0, 0))
            if revision and first_image is None:
                return
            self.images = images
            self.managed_revision = revision
            self.acknowledged = None
            self.current_index = 0
            self.current_duration = images[0].get('duration', 10) if images else 10
            self.last_image_change = time.monotonic()
            self.preloaded_image, self.preloaded_pos = first_image, position

    def report_applied(self):
        if self.managed_revision and self.managed_revision != self.acknowledged:
            try:
                response = requests.post(WEB_URL + '/api/player-applied', json=self.managed_revision, timeout=2)
                if response.status_code == 204:
                    self.acknowledged = self.managed_revision
            except requests.RequestException:
                pass
    
    def run(self):
        print("Slideshow display starting...")
        
        clock = pygame.time.Clock()
        running = True
        
        while running:
            current_time = time.monotonic()
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        self.last_image_change = 0
            
            checking = not self.last_check or current_time - self.last_check > CHECK_INTERVAL
            if checking:
                self.refresh_playlist()
                self.last_check = current_time
            if self.screen is None:
                clock.tick(30)
                continue

            if self.images:
                if current_time - self.last_image_change > self.current_duration:
                    self.current_index = (self.current_index + 1) % len(self.images)
                    self.last_image_change = current_time
                    self.preloaded_image = None
                
                current_image_data = self.images[self.current_index]
                self.current_duration = current_image_data.get('duration', 10)
                
                if self.preloaded_image is None:
                    self.preloaded_image, self.preloaded_pos = self.load_image(current_image_data)
                
                if self.preloaded_image:
                    self.screen.fill((0, 0, 0))
                    self.screen.blit(self.preloaded_image, self.preloaded_pos)
                    pygame.display.flip()
                    if checking:
                        self.report_applied()
                else:
                    self.screen.fill((0, 0, 0))
                    pygame.display.flip()
            else:
                self.screen.fill((0, 0, 0))
                font = pygame.font.Font(None, 74)
                text = font.render("No Images", True, (128, 128, 128))
                text_rect = text.get_rect(center=self.screen.get_rect().center)
                self.screen.blit(text, text_rect)
                pygame.display.flip()
            
            clock.tick(30)
        
        pygame.quit()

if __name__ == '__main__':
    time.sleep(5)
    display = SlideshowDisplay()
    display.run()
