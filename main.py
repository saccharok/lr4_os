import sys
import random
from model import Model
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLabel, QPushButton, QRadioButton, 
                            QButtonGroup, QSpinBox, QGroupBox, QGridLayout)
from PyQt6.QtGui import QPainter, QColor, QFont, QPen, QBrush, QLinearGradient

COLORS = {
    'blue': '#3333FF',
    'blue_light': '#6666FF',
    'blue_dark': '#0000CC',
    'gray': '#D9D9D9',
    'gray_dark': '#E0E0E0',
    'white': '#FFFFFF',
    'green': '#4CAF50',
    'red': '#F44336',
    'orange': '#FF9800',
    'yellow': '#FFEB3B'
}

class AnimatedVisualization(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.model = None
        self.current_access = None
        self.animation_phase = 0
        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self.updateAnimation)
        self.animation_timer.start(50)  

        self.access_arrow_pos = 0
        self.access_phase = 0
        self.memory_highlight = -1
        self.tlb_highlight = -1
        self.page_fault_effect = 0

        self.memory_frames = []
        self.tlb_entries = []
        self.page_table = []
        self.stats = {}
        
        self.setMinimumSize(900, 600)
        
    def setModel(self, model):
        self.model = model
        
    def updateAnimation(self):
        self.animation_phase = (self.animation_phase + 1) % 100
        if self.current_access:
            self.access_phase += 1
            if self.access_phase > 100:
                self.access_phase = 0

            self.access_arrow_pos = self.access_phase / 100.0

            if self.current_access.get('tlb_hit'):
                if 20 < self.access_phase < 40 or 60 < self.access_phase < 80:
                    self.tlb_highlight = 0.5 + 0.5 * abs((self.access_phase - 30) / 10)
                else:
                    self.tlb_highlight = 0

            if self.current_access.get('page_fault'):
                self.page_fault_effect = min(1.0, self.page_fault_effect + 0.02)
            else:
                self.page_fault_effect = max(0, self.page_fault_effect - 0.02)
        
        self.update()
        
    def setCurrentAccess(self, access_data):
        self.current_access = access_data
        self.access_phase = 0
        self.access_arrow_pos = 0
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        width = self.width()
        height = self.height()

        gradient = QLinearGradient(0, 0, width, height)
        gradient.setColorAt(0, QColor('#F8F9FA'))
        gradient.setColorAt(1, QColor('#E9ECEF'))
        painter.fillRect(self.rect(), gradient)
        
        if not self.model:
            self.drawPlaceholder(painter, width, height)
            return

        state = self.model.getSysState()
        if not state:
            self.drawPlaceholder(painter, width, height)
            return
            
        sys_state = state.get('system_state', {})

        self.memory_frames = sys_state.get('memoryFrames', [])
        self.tlb_entries = sys_state.get('tlbEntries', [])
        self.page_table = sys_state.get('pageTable', [])
        self.stats = sys_state.get('stats', {})

        self.drawCPU(painter, width, height)
        self.drawTLB(painter, width, height)
        self.drawPageTable(painter, width, height)
        self.drawPhysicalMemory(painter, width, height)

        self.drawConnections(painter, width, height)

        if self.current_access:
            self.drawCurrentAccess(painter, width, height)

        self.drawStatistics(painter, width, height)
        
    def drawPlaceholder(self, painter, width, height):
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setFont(QFont("Century Gothic", 14, QFont.Weight.Bold))
        painter.drawText(int(width//2 - 150), int(height//2), "Модель не инициализирована")
        painter.setFont(QFont("Century Gothic", 10))
        painter.drawText(int(width//2 - 100), int(height//2 + 30), "Небходимо настроить параметры и запустить симуляцию")
        
    def drawCPU(self, painter, width, height):
        cpu_x = 50
        cpu_y = 50
        cpu_width = 120
        cpu_height = 80

        painter.setPen(QPen(QColor(COLORS['blue']), 3))
        painter.setBrush(QBrush(QColor('#E3F2FD')))
        painter.drawRoundedRect(cpu_x, cpu_y, cpu_width, cpu_height, 15, 15)

        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setFont(QFont("Century Gothic", 10, QFont.Weight.Bold))
        painter.drawText(cpu_x + 20, cpu_y + 45, "CPU")

        if self.current_access:
            alpha = int(100 + 155 * abs((self.animation_phase % 50) - 25) / 25)
            painter.setBrush(QBrush(QColor(COLORS['blue'] + f"{alpha:02x}")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(cpu_x + cpu_width - 30, cpu_y + 15, 10, 10)
            
    def drawTLB(self, painter, width, height):
        tlb_x = 200
        tlb_y = 50
        tlb_width = 180
        tlb_height = 120
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setBrush(QBrush(QColor('#F3E5F5')))
        painter.drawRoundedRect(tlb_x, tlb_y, tlb_width, tlb_height, 10, 10)
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setFont(QFont("Century Gothic", 10, QFont.Weight.Bold))
        painter.drawText(tlb_x + 10, tlb_y + 20, "TLB")
        
        if self.tlb_highlight > 0:
            painter.setPen(QPen(QColor(255, 255, 0, int(200 * self.tlb_highlight)), 3))
            painter.drawRoundedRect(tlb_x-5, tlb_y-5, tlb_width+10, tlb_height+10, 12, 12)
        
        painter.setPen(QPen(QColor(COLORS['blue_dark']), 1))
        painter.setFont(QFont("Century Gothic", 8))
        
        entries_to_show = min(4, len(self.tlb_entries))
        for i, entry in enumerate(self.tlb_entries[:entries_to_show]):
            entry_y = tlb_y + 35 + i * 20
            status = "✓" if entry['valid'] else "✗"
            color = COLORS['green'] if entry['valid'] else COLORS['red']
            painter.setPen(QPen(QColor(color)))
            painter.drawText(tlb_x + 10, entry_y, f"{status} VPN:{entry['vpn']:04X}→F{entry['frame']}")
            
    def drawPageTable(self, painter, width, height):
        pt_x = 400
        pt_y = 50
        pt_width = 180
        pt_height = 120
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setBrush(QBrush(QColor('#E8F5E9')))
        painter.drawRoundedRect(pt_x, pt_y, pt_width, pt_height, 10, 10)
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setFont(QFont("Century Gothic", 10, QFont.Weight.Bold))
        painter.drawText(pt_x + 10, pt_y + 20, "Таблица страниц")
        
        painter.setPen(QPen(QColor(COLORS['blue_dark']), 1))
        painter.setFont(QFont("Century Gothic", 8))
        
        if self.page_table:
            for i, entry in enumerate(self.page_table[:3]):
                entry_y = pt_y + 35 + i * 20
                painter.drawText(pt_x + 10, entry_y, f"VPN:{entry['vpn']:04X}→F{entry['frame']}")
        else:
            painter.drawText(pt_x + 10, pt_y + 50, "Нет записей")
            
    def drawPhysicalMemory(self, painter, width, height):
        mem_x = 10
        mem_y = 180
        mem_width = width - 30
        mem_height = height - 340
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setBrush(QBrush(QColor('#FFF3E0')))
        painter.drawRoundedRect(int(mem_x), int(mem_y), int(mem_width), int(mem_height), 15, 15)
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setFont(QFont("Century Gothic", 12, QFont.Weight.Bold))
        painter.drawText(int(mem_x + 20), int(mem_y + 25), "ФИЗИЧЕСКАЯ ПАМЯТЬ")
        
        used = self.stats.get('usedFrames', 0)
        total = self.stats.get('totalFrames', 64)
        usage = self.stats.get('memoryUsage', '0%')
        
        painter.setFont(QFont("Century Gothic", 9))
        painter.drawText(int(mem_x + mem_width - 250), int(mem_y + 25), 
                        f"Использовано: {used}/{total} фреймов ({usage})")
        
        frame_count = min(128, len(self.memory_frames))
        frames_per_row = 8
        rows_to_show = min(16, (frame_count + frames_per_row - 1) // frames_per_row)
        
        frame_padding = 5
        available_width = mem_width - 50
        frame_width = available_width / frames_per_row - 10
        
        available_height = mem_height - 70
        frame_height = min(50, available_height / rows_to_show - frame_padding)
        
        for i, frame in enumerate(self.memory_frames[:frame_count]):
            row = i // frames_per_row
            col = i % frames_per_row
            
            if row >= rows_to_show:
                break
                
            frame_x = mem_x + 40 + col * (frame_width + frame_padding)
            frame_y = mem_y + 50 + row * (frame_height + frame_padding)
            
            if frame['vpn'] is None:
                frame_color = QColor('#C8E6C9')
            else:
                frame_color = QColor('#90CAF9')
            
            if self.current_access and self.current_access.get('physical_frame') == frame['frame']:
                painter.setPen(QPen(QColor(COLORS['yellow']), 2))
            else:
                painter.setPen(QPen(QColor(COLORS['blue']), 1))
            
            painter.setBrush(QBrush(frame_color))
            painter.drawRoundedRect(int(frame_x), int(frame_y), int(frame_width), int(frame_height), 6, 6)
            
            painter.setPen(QPen(QColor(COLORS['blue_dark']), 1))
            painter.setFont(QFont("Century Gothic", 7))
            
            if frame['vpn'] is not None:
                painter.drawText(int(frame_x + 3), int(frame_y + 12), f"F{frame['frame']}")
                painter.drawText(int(frame_x + 3), int(frame_y + 24), f"VPN:{frame['vpn']:04X}")
                
                flags = ""
                if frame['R']: flags += "R"
                if frame['M']: flags += "M"
                if flags:
                    painter.drawText(int(frame_x + 3), int(frame_y + 36), f"{flags}")
            else:
                painter.drawText(int(frame_x + 5), int(frame_y + 18), "FREE")
        
    def drawConnections(self, painter, width, height):
        painter.setPen(QPen(QColor(COLORS['blue']), 2, Qt.PenStyle.DashLine))

        painter.drawLine(170, 90, 200, 90)
        painter.drawLine(380, 90, 400, 90)
        painter.drawLine(580, 90, 580, 160)
        painter.drawLine(170, 130, 170, 160)
        
    def drawCurrentAccess(self, painter, width, height):
        if not self.current_access:
            return
            
        access_info = self.current_access.get('access_info', {})
        trans = self.current_access.get('address_translation', {})
        panel_x = width - 350
        panel_y = 60  
        panel_width = 320
        panel_height = 120
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        if trans.get('tlb_hit'):
            painter.setBrush(QBrush(QColor('#E8F5E9')))
        elif trans.get('page_fault'):
            painter.setBrush(QBrush(QColor('#FFEBEE')))
        else:
            painter.setBrush(QBrush(QColor('#E3F2FD')))
        painter.drawRoundedRect(int(panel_x), int(panel_y), int(panel_width), int(panel_height), 10, 10)
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setFont(QFont("Century Gothic", 11, QFont.Weight.Bold))
        painter.drawText(int(panel_x + 10), int(panel_y + 25), "ТЕКУЩЕЕ ОБРАЩЕНИЕ")
        
        painter.setPen(QPen(QColor(COLORS['blue_dark']), 1))
        painter.setFont(QFont("Century Gothic", 9))
        
        address = access_info.get('address', '0x00000000')
        painter.drawText(int(panel_x + 10), int(panel_y + 45), f"Адрес: {address}")
        painter.drawText(int(panel_x + 10), int(panel_y + 60), f"Операция: {access_info.get('operation', 'Чтение')}")
        
        status_y = panel_y + 80
        if trans.get('tlb_hit'):
            painter.setPen(QPen(QColor(COLORS['green']), 2))
            painter.drawText(int(panel_x + 10), int(status_y), "✓ TLB HIT")
        elif trans.get('page_fault'):
            painter.setPen(QPen(QColor(COLORS['red']), 2))
            painter.drawText(int(panel_x + 10), int(status_y), "✗ PAGE FAULT")
            if trans.get('victim_page'):
                painter.drawText(int(panel_x + 10), int(status_y + 15), 
                                f"Вытеснена VPN: {trans['victim_page']:04X}")
        else:
            painter.setPen(QPen(QColor(COLORS['blue']), 2))
            painter.drawText(int(panel_x + 10), int(status_y), "→ PAGE TABLE WALK")
            
        if trans.get('physical_frame') is not None:
            painter.setPen(QPen(QColor(COLORS['blue_dark']), 1))
            painter.drawText(int(panel_x + 10), int(status_y + 30), 
                        f"Физический фрейм: {trans['physical_frame']}")
            
    def drawStatistics(self, painter, width, height):
        stats_x = 50
        stats_y = height - 65
        stats_width = width - 100
        stats_height = 50
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setBrush(QBrush(QColor('#F5F5F5')))
        painter.drawRoundedRect(int(stats_x), int(stats_y), int(stats_width), int(stats_height), 10, 10)
        
        painter.setPen(QPen(QColor(COLORS['blue']), 2))
        painter.setFont(QFont("Century Gothic", 10, QFont.Weight.Bold))
        painter.drawText(int(stats_x + 10), int(stats_y + 15), "СТАТИСТИКА")
        
        painter.setPen(QPen(QColor(COLORS['blue_dark']), 1))
        painter.setFont(QFont("Century Gothic", 8))
        
        indicators = [
            (f"TLB Hit Rate: {self.stats.get('tlbHitRate', '0%')}", int(stats_x + 10), int(stats_y + 30)),
            (f"Page Faults: {self.stats.get('pageFaults', 0)}", int(stats_x + 200), int(stats_y + 30)),
            (f"Writebacks: {self.stats.get('writebacks', 0)}", int(stats_x + 400), int(stats_y + 30)),
            (f"Table Walks: {self.stats.get('pageTableWalks', 0)}", int(stats_x + 600), int(stats_y + 30)),
        ]
        
        for text, x, y in indicators:
            painter.drawText(x, y, text)

class StyledGroupBox(QGroupBox):
    def __init__(self, title="", parent=None):
        super().__init__(title, parent)
        self.setStyleSheet(f"""
            QGroupBox {{
                font-family: 'Century Gothic';
                font-size: 11px;
                font-weight: bold;
                color: {COLORS['blue']};
                border: 2px solid {COLORS['blue']};
                border-radius: 12px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: {COLORS['white']};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                background-color: {COLORS['white']};
            }}
        """)

class ControlPanel(QWidget):
    parametersChanged = pyqtSignal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUI()
        
    def setupUI(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)
        
        title = QLabel("ПАРАМЕТРЫ СИСТЕМЫ")
        title.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 14px;
                font-weight: bold;
                color: {COLORS['blue']};
                padding: 5px;
            }}
        """)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        phys_group = StyledGroupBox("Физическая память")
        phys_layout = QVBoxLayout()
        phys_layout.setSpacing(4)
        
        self.phys_alg_group = QButtonGroup(self)
        phys_algorithms = ["FIFO", "LRU", "Clock", "Working Set", "WSClock"]
        
        for algo in phys_algorithms:
            radio = self.createRadioButton(algo)
            self.phys_alg_group.addButton(radio)
            phys_layout.addWidget(radio)
            if algo == "FIFO":
                radio.setChecked(True)
        
        frames_layout = QHBoxLayout()
        frames_label = QLabel("Фреймы:")
        frames_label.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 10px;
                background-color: {COLORS['white']};
            }}
        """)
        self.frame_spin = self.createSpinBox(64, 4, 128)
        frames_layout.addWidget(frames_label)
        frames_layout.addWidget(self.frame_spin)
        frames_layout.addStretch()
        phys_layout.addLayout(frames_layout)
        
        phys_group.setLayout(phys_layout)
        layout.addWidget(phys_group)
        
        tlb_group = StyledGroupBox("TLB (Виртуальная память)")
        tlb_layout = QVBoxLayout()
        tlb_layout.setSpacing(6)
        
        self.tlb_alg_group = QButtonGroup(self)
        tlb_algorithms = ["LRU", "RR"]
        
        for algo in tlb_algorithms:
            radio = self.createRadioButton("LRU" if algo == "LRU" else "Round Robin")
            self.tlb_alg_group.addButton(radio)
            tlb_layout.addWidget(radio)
            if algo == "LRU":
                radio.setChecked(True)
        
        tlb_size_layout = QHBoxLayout()
        tlb_size_label = QLabel("Размер:")
        tlb_size_label.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 10px;
                background-color: {COLORS['white']};
            }}
        """)
        self.tlb_spin = self.createSpinBox(16, 4, 16)
        tlb_size_layout.addWidget(tlb_size_label)
        tlb_size_layout.addWidget(self.tlb_spin)
        tlb_size_layout.addStretch()
        tlb_layout.addLayout(tlb_size_layout)
        
        tlb_group.setLayout(tlb_layout)
        layout.addWidget(tlb_group)
        
        sim_group = StyledGroupBox("Симуляция")
        sim_layout = QVBoxLayout()
        sim_layout.setSpacing(6)
        
        access_layout = QHBoxLayout()
        access_label = QLabel("Обращения:")
        access_label.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 10px;
                background-color: {COLORS['white']};
            }}
        """)
        self.access_spin = self.createSpinBox(100, 10, 1000)
        access_layout.addWidget(access_label)
        access_layout.addWidget(self.access_spin)
        access_layout.addStretch()
        sim_layout.addLayout(access_layout)
        
        tau_layout = QHBoxLayout()
        tau_label = QLabel("Время жизни (τ):")
        tau_label.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 10px;
                background-color: {COLORS['white']};
            }}
        """)
        self.tau_spin = self.createSpinBox(10, 1, 100)
        tau_layout.addWidget(tau_label)
        tau_layout.addWidget(self.tau_spin)
        tau_layout.addStretch()
        sim_layout.addLayout(tau_layout)
        
        sim_group.setLayout(sim_layout)
        layout.addWidget(sim_group)
        
        for spin in [self.frame_spin, self.tlb_spin, self.access_spin, self.tau_spin]:
            spin.valueChanged.connect(self.emitParameters)
        
        for radio in self.phys_alg_group.buttons() + self.tlb_alg_group.buttons():
            radio.toggled.connect(self.emitParameters)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def createRadioButton(self, text):
        radio = QRadioButton(text)
        radio.setStyleSheet(f"""
            QRadioButton {{
                font-family: 'Century Gothic';
                font-size: 10px;
                spacing: 5px;
                background-color: {COLORS['white']};
            }}
            QRadioButton::indicator {{
                width: 14px;
                height: 14px;
            }}
            QRadioButton::indicator:unchecked {{
                border: 2px solid {COLORS['blue']};
                border-radius: 7px;
                background-color: {COLORS['white']};
            }}
            QRadioButton::indicator:checked {{
                border: 2px solid {COLORS['blue']};
                border-radius: 7px;
                background-color: {COLORS['blue']};
            }}
        """)
        return radio
    
    def createSpinBox(self, value, min_val, max_val):
        spin = QSpinBox()
        spin.setRange(min_val, max_val)
        spin.setValue(value)
        spin.setStyleSheet(f"""
            QSpinBox {{
                font-family: 'Century Gothic';
                font-size: 10px;
                border: 1px solid {COLORS['blue']};
                border-radius: 4px;
                padding: 3px;
                min-width: 60px;
                background-color: {COLORS['white']};
            }}
            QSpinBox::up-button, QSpinBox::down-button {{
                width: 15px;
                border: 1px solid {COLORS['blue']};
            }}
        """)
        return spin
    
    def emitParameters(self):
        checked_phys = None
        for btn in self.phys_alg_group.buttons():
            if btn.isChecked():
                checked_phys = btn.text()
                break
                
        checked_tlb = None
        for btn in self.tlb_alg_group.buttons():
            if btn.isChecked():
                checked_tlb = "LRU" if btn.text() == "LRU" else "RR"
                break
        
        params = {
            'physical_algorithm': checked_phys,
            'tlb_algorithm': checked_tlb,
            'physical_frames': self.frame_spin.value(),
            'tlb_size': self.tlb_spin.value(),
            'num_accesses': self.access_spin.value(),
            'tau': self.tau_spin.value()
        }
        self.parametersChanged.emit(params)

class StyledButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setStyleSheet(f"""
            QPushButton {{
                font-family: 'Century Gothic';
                font-size: 12px;
                font-weight: bold;
                color: {COLORS['white']};
                background-color: {COLORS['blue']};
                border: none;
                border-radius: 8px;
                padding: 10px;
                min-height: 30px;
            }}
            QPushButton:hover {{
                background-color: {COLORS['blue_light']};
            }}
            QPushButton:pressed {{
                background-color: {COLORS['blue_dark']};
            }}
            QPushButton:disabled {{
                background-color: {COLORS['gray_dark']};
                color: {COLORS['white']};
            }}
        """)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.model = Model()
        self.simulation_timer = QTimer()
        self.simulation_timer.timeout.connect(self.stepSimulation)
        self.simulation_timer.setInterval(200)
        
        self.setupUI()
        
    def setupUI(self):
        font = QFont("Century Gothic")
        QApplication.setFont(font)
        
        self.setWindowTitle("Визуальная модель управления памятью ОС")
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        left_panel = QWidget()
        left_panel.setFixedWidth(280)
        left_panel.setStyleSheet(f"background-color: {COLORS['gray']};")
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)
        
        title = QLabel("Управление памятью ОС")
        title.setStyleSheet("""
            QLabel {
                color: #3333FF;
                font-size: 20px;
                font-family: 'Century Gothic';
                font-weight: bold;
                background-color: transparent;
            }
        """)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left_layout.addWidget(title)
        
        self.control_panel = ControlPanel()
        self.control_panel.parametersChanged.connect(self.updateModelParameters)
        left_layout.addWidget(self.control_panel)
        
        buttons_layout = QGridLayout()
        buttons_layout.setSpacing(8)
        
        self.start_btn = StyledButton("СТАРТ")
        self.start_btn.clicked.connect(self.startSimulation)
        
        self.pause_btn = StyledButton("ПАУЗА")
        self.pause_btn.clicked.connect(self.pauseSimulation)
        self.pause_btn.setEnabled(False)
        
        self.stop_btn = StyledButton("СТОП")
        self.stop_btn.clicked.connect(self.stopSimulation)
        
        buttons_layout.addWidget(self.start_btn, 0, 0)
        buttons_layout.addWidget(self.pause_btn, 0, 1)
        buttons_layout.addWidget(self.stop_btn, 0, 2)
        
        left_layout.addLayout(buttons_layout)
        
        #удален QProgressBar
        
        left_layout.addStretch()
        main_layout.addWidget(left_panel)
        
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        self.viz_widget = AnimatedVisualization()
        self.viz_widget.setModel(self.model)
        right_layout.addWidget(self.viz_widget)
        
        main_layout.addWidget(right_panel, 1)
        
        self.emitInitialParameters()
        
    def emitInitialParameters(self):
        params = {
            'physical_algorithm': 'FIFO',
            'tlb_algorithm': 'LRU',
            'physical_frames': 64,
            'tlb_size': 16,
            'num_accesses': 100,
            'tau': 10
        }
        self.updateModelParameters(params)
        
    def updateModelParameters(self, params):
        self.model.setParams(**params)
        self.viz_widget.update()
        
    def startSimulation(self):
        if not self.model.is_running:
            self.model.start()
            self.simulation_timer.start()
            self.start_btn.setEnabled(False)
            self.pause_btn.setEnabled(True)
            self.stop_btn.setEnabled(True)
            
    def pauseSimulation(self):
        if self.model.is_running:
            if self.model.is_paused:
                self.model.resume()
                self.simulation_timer.start()
                self.pause_btn.setText("ПАУЗА")
            else:
                self.model.pause()
                self.simulation_timer.stop()
                self.pause_btn.setText("ПРОДОЛЖИТЬ")
                
    def stopSimulation(self):
        self.model.stop()
        self.simulation_timer.stop()
        self.start_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.pause_btn.setText("ПАУЗА")
        
    def stepSimulation(self):
        result = self.model.step()
        if result:
            self.viz_widget.setCurrentAccess(result)
            
            if self.model.getSysState().get('simulation_info', {}).get('current_step', 0) >= \
               self.model.getSysState().get('simulation_info', {}).get('total_steps', 0):
                self.stopSimulation()
        else:
            self.stopSimulation()
            
    def showEvent(self, event):
        super().showEvent(event)
        self.showFullScreen()
        
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() == Qt.Key.Key_Space:
            if self.model.is_running:
                self.pauseSimulation()
            else:
                self.startSimulation()
        elif event.key() == Qt.Key.Key_S and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.startSimulation()
        elif event.key() == Qt.Key.Key_P and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.pauseSimulation()
        elif event.key() == Qt.Key.Key_T and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.stopSimulation()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    font = QFont("Century Gothic")
    app.setFont(font)
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec())