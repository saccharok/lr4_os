import random
from typing import List, Dict, Tuple, Any
from algs import FIFO, LRU, Clock, WorkingSet, WSClock, RR
from memory_manager import MemoryManager


class Model:
    ALGORITHM_MAP = {
        "FIFO": FIFO,
        "LRU": LRU,
        "Clock": Clock,
        "Working Set": WorkingSet,
        "WSClock": WSClock,
        "RR": RR
    }
    
    #конструктор
    def __init__(self):
        #параметры памяти
        self.physical_frames = 64
        self.tlb_size = 16
        self.page_size = 4096
        
        #алгоритмы пользователя
        self.physical_algorithm = "FIFO"
        self.tlb_algorithm = "LRU"
        
        self.tau = 10 #Working Set и WSClock
        self.window_size = 10 #Working Set
        
        #симуляция
        self.num_accesses = 100
        
        #система
        self.memory_manager = None
        self.is_running = False
        self.is_paused = False
        self.current_step = 0
        self.access_history = []
        self.generated_accesses = []
        self.statistics_history = []
        
        #шаг
        self.current_step_data = None
        
        self.initSys()
    
    #инициализация
    def initSys(self):
        self.createMM()
        self.generateAccesses()
        self.resetState()
    
    #создание менеджера памяти
    def createMM(self):
        phys_alg = self.createAlg(self.physical_algorithm)
        tlb_alg = self.createAlg(self.tlb_algorithm)
                
        self.memory_manager = MemoryManager(phys_alg, tlb_alg)
        
        self.memory_manager.configureSystem(
            numFrames=self.physical_frames,
            tlbSize=self.tlb_size,
            pageSize=self.page_size
        )
    
    #создание алгоритма по выбору
    def createAlg(self, algorithm_name: str):
        algorithm_class = self.ALGORITHM_MAP[algorithm_name]
        
        if algorithm_name == "Working Set":
            return algorithm_class(window_size=self.window_size)
        elif algorithm_name == "WSClock":
            return algorithm_class(tau=self.tau)
        else:
            return algorithm_class()
    
    #обращение к памяти
    def generateAccesses(self):
        self.generated_accesses = []
        num_pages = self.physical_frames * 4 
        
        hot_pages = random.sample(range(num_pages), max(1, num_pages // 4))
        
        for i in range(self.num_accesses):
            if random.random() < 0.7:
                page = random.choice(hot_pages)
            else:
                page = random.randint(0, num_pages - 1)
                
            addr = page * self.page_size + random.randint(0, self.page_size - 1)

            is_write = random.random() < 0.3  
            
            self.generated_accesses.append((addr, is_write))
    
    #сброс состояния
    def resetState(self):
        self.is_running = False
        self.is_paused = False
        self.current_step = 0
        self.access_history = []
        self.statistics_history = []
        self.current_step_data = None
    
    #параметры из интерфейса
    def setParams(self, **params):
        for key, value in params.items():
            if hasattr(self, key):
                setattr(self, key, value)
                
        important_params = ['physical_algorithm', 'tlb_algorithm', 
                           'physical_frames', 'tlb_size']
        
        if any(key in important_params for key in params.keys()):
            self.initSys()
    
    #пуск
    def start(self):
        if not self.memory_manager:
            self.initSys()
        
        self.is_running = True
        self.is_paused = False
    
    #пауза
    def pause(self):
        self.is_paused = True
    
    #продолжить
    def resume(self):
        self.is_paused = False
    
    #остановка 
    def stop(self):
        self.is_running = False
        self.is_paused = False
    
    #шаг
    def step(self) -> Dict[str, Any]:
        if not self.checkStep():
            return None
        
        address, is_write = self.generated_accesses[self.current_step]
        result = self.memory_manager.accessMemory(address, is_write)
        self.access_history.append(result)
        
        stats = self.memory_manager.getStatistics()
        self.statistics_history.append({
            'step': self.current_step,
            'stats': stats
        })
        
        visualization_data = self.prepare(address, is_write, result)
        self.current_step_data = visualization_data
        
        self.current_step += 1
        
        if self.current_step >= len(self.generated_accesses):
            self.is_running = False
        
        return visualization_data
    
    #можно ли сделать шаг
    def checkStep(self) -> bool:
        return (self.is_running and 
                not self.is_paused and 
                self.current_step < len(self.generated_accesses))
    
    #подготовка данных к отображению
    def prepare(self, address: int, is_write: bool, result: Dict[str, Any]) -> Dict[str, Any]:
        access_info = {
            'address': f"0x{address:08X}",
            'address_int': address,  # добавляем числовое представление
            'virtual_page': address >> 12,
            'offset': address & 0xFFF,
            'operation': 'Запись' if is_write else 'Чтение'
        }
        
        address_translation = {
            'tlb_hit': result['tlbHit'],
            'page_fault': result['pageFault'],
            'physical_frame': result['physicalFrame']
        }
        
        if result['pageFault']:
            address_translation.update({
                'victim_page': result['victimPage'],
                'writeback': result['writeback']
            })
            
        visualization_data = {
            'access_info': access_info,
            'address_translation': address_translation,
            'system_state': self.memory_manager.getSystemState(),
            'is_completed': self.current_step >= len(self.generated_accesses) - 1
        }
        
        return visualization_data
    
    #полный сброс
    def reset(self):
        if self.memory_manager:
            self.memory_manager.resetSystem()
        
        self.resetState()
        self.generateAccesses()
    
    #текущее состояние
    def getSysState(self) -> Dict[str, Any]:
        if not self.memory_manager:
            return {}
        
        return {
            'system_state': self.memory_manager.getSystemState(),
            'simulation_info': {
                'is_running': self.is_running,
                'is_paused': self.is_paused,
                'current_step': self.current_step,
                'total_steps': len(self.generated_accesses),
                'progress': self.calcProgress()
            },
            'parameters': self.geteParams(),
            'last_step_data': self.current_step_data
        }
    
    #прогресс симуляции
    def calcProgress(self) -> float:
        if not self.generated_accesses:
            return 0.0
        return (self.current_step / len(self.generated_accesses)) * 100
    
    #текущие параметры
    def geteParams(self) -> Dict[str, Any]:
        return {
            'physical_algorithm': self.physical_algorithm,
            'tlb_algorithm': self.tlb_algorithm,
            'physical_frames': self.physical_frames,
            'tlb_size': self.tlb_size,
            'num_accesses': self.num_accesses
        }
    
    #история статистики
    def getStatHist(self) -> List[Dict[str, Any]]:
        return self.statistics_history
    
    #история обращений
    def getAccessHist(self) -> List[Dict[str, Any]]:
        return self.access_history