from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Set
import time

#базовый интерфейс
@dataclass
class ReplaceAlg(ABC):
    @abstractmethod #выбрать жертву
    def selectVictim(self, presentPages: Set[int]) -> Optional[int]:
        pass
    
    @abstractmethod #обработка доступа к странице
    def onPageAccess(self, pageNumber: int):
        pass
    
    @abstractmethod #обработка загрузки новой страницы
    def onPageLoad(self, pageNumber: int):
        pass
    
    #получить название алгоритма
    def getName(self) -> str:
        return self.__class__.__name__
    
    #сброс состояния алгоритма
    def reset(self):
        pass


@dataclass #Алгоритм FIFO
class FIFO(ReplaceAlg):
    queue: List[int] = field(default_factory=list) #очередь страниц в порядке их загрузки
    
    #выбор жертвы в FIFO - первую в очереди
    def selectVictim(self, presentPages: Set[int]) -> Optional[int]:
        for page in self.queue:
            if page in presentPages:
                return page
        return None
    
    #обработка доступа к странице (игнор)
    def onPageAccess(self, pageNumber: int):
        pass
    
    #обработка загрузки новой страницы (добавление в конец очереди)
    def onPageLoad(self, pageNumber: int):
        if pageNumber not in self.queue:
            self.queue.append(pageNumber)
    
    #очистка очереди
    def reset(self):
        self.queue.clear()
    
    #информация
    def __str__(self) -> str:
        return f"FIFO (очередь: {len(self.queue)} страниц)"


@dataclass #Алгоритм LRU
class LRU(ReplaceAlg):
    accessTimes: Dict[int, float] = field(default_factory=dict) #словарь для хранения номера и последнего времени доступа стр
    
    #выбор жертвы - с самым старым временем доступа
    def selectVictim(self, presentPages: Set[int]) -> Optional[int]:
        if not self.accessTimes:
            return None
        
        oldestTime = float('inf')
        oldestPage = None
        
        for page, lastAccess in self.accessTimes.items():
            if page in presentPages and lastAccess < oldestTime:
                oldestTime = lastAccess
                oldestPage = page
        
        return oldestPage
    
    #обновление времени последнего доступа
    def onPageAccess(self, pageNumber: int):
        self.accessTimes[pageNumber] = time.time()
    
    #обработка загрузки - считается испольхованной
    def onPageLoad(self, pageNumber: int):
        self.accessTimes[pageNumber] = time.time()
    
    #сброс - очистка истории доступа
    def reset(self):
        self.accessTimes.clear()
    
    #информация
    def __str__(self) -> str:
        return f"LRU (отслеживается {len(self.accessTimes)} страниц)"


@dataclass #Алгоритм Clock
class Clock(ReplaceAlg):
    clockHand: int = 0 #позиция стрелки
    referenceBits: Dict[int, bool] = field(default_factory=dict) #биты обращения - R
    pageList: List[int] = field(default_factory=list) #список страниц в порядке обхода
    
    #выбор жертвы - R = False (0)
    def selectVictim(self, presentPages: Set[int]) -> Optional[int]:
        if not self.pageList:
            return None
        
        for _ in range(len(self.pageList) * 2):
            currentPage = self.pageList[self.clockHand]
            
            if currentPage in presentPages:
                if not self.referenceBits.get(currentPage, False):
                    return currentPage
                else:
                    self.referenceBits[currentPage] = False
            
            #переместить стрелку
            self.clockHand = (self.clockHand + 1) % len(self.pageList)
        
        #два оборота максимум
        return self.pageList[self.clockHand] if self.pageList else None
    
    #установка R в True (1)
    def onPageAccess(self, pageNumber: int):
        self.referenceBits[pageNumber] = True
    
    #загрузка новой страницы в список и установка R
    def onPageLoad(self, pageNumber: int):
        if pageNumber not in self.pageList:
            self.pageList.append(pageNumber)
        self.referenceBits[pageNumber] = True
    
    #сброс состояния алгоритма
    def reset(self):
        self.clockHand = 0
        self.referenceBits.clear()
        self.pageList.clear()
    
    #информация
    def __str__(self) -> str:
        inactive = sum(1 for r in self.referenceBits.values() if not r)
        return f"Clock (список: {len(self.pageList)} стр., R=0: {inactive})"


@dataclass #Алгоритм Round Robin (RR)
class RR(ReplaceAlg):
    pageList: List[int] = field(default_factory=list) #список страниц в порядке загрузки
    nextVictimIndex: int = 0 #указатель на следующую страницу для вытеснения
    
    #выбор жертвы - следующая страница по кругу
    def selectVictim(self, presentPages: Set[int]) -> Optional[int]:
        if not self.pageList:
            return None
        
        for _ in range(len(self.pageList)):
            currentPage = self.pageList[self.nextVictimIndex]
            
            if currentPage in presentPages:
                victim = currentPage
                self.nextVictimIndex = (self.nextVictimIndex + 1) % len(self.pageList)
                return victim
            
            self.nextVictimIndex = (self.nextVictimIndex + 1) % len(self.pageList)
        
        return None
    
    #обработка доступа к странице (игнор в RR)
    def onPageAccess(self, pageNumber: int):
        pass
    
    #обработка загрузки новой страницы
    def onPageLoad(self, pageNumber: int):
        if pageNumber not in self.pageList:
            self.pageList.append(pageNumber)
    
    #сброс состояния алгоритма
    def reset(self):
        self.pageList.clear()
        self.nextVictimIndex = 0
    
    #информация
    def __str__(self) -> str:
        return f"RR (список: {len(self.pageList)} стр., указатель: {self.nextVictimIndex})"


@dataclass #Алгоритм рабочего набора 
class WorkingSet(ReplaceAlg):
    window_size: int = 10 #временное окно для определения рабочего набора (T)
    accessHistory: Dict[int, List[float]] = field(default_factory=dict) #словарь с историей обращений (список времени)
    timeCounter: float = field(default_factory=time.time) #текущее время в системе
    
    #поиск жертвы - последнее обращение было раньше чем currentTime - windowSize
    def selectVictim(self, presentPages: Set[int]) -> Optional[int]:
        currentTime = self.timeCounter

        pagesOutsideWorkingSet = []
        
        for page in presentPages:
            if page in self.accessHistory:
                accessTimes = self.accessHistory[page]
                if accessTimes:
                    lastAccess = accessTimes[-1]
                    if currentTime - lastAccess > self.window_size:
                        pagesOutsideWorkingSet.append((page, lastAccess))
        
        if pagesOutsideWorkingSet:
            pagesOutsideWorkingSet.sort(key=lambda x: x[1])
            return pagesOutsideWorkingSet[0][0]
        
        return None
    
    #обработка доступа - добавление времени в журнал (список) обращений к таблице
    def onPageAccess(self, pageNumber: int):
        self.timeCounter = time.time()
        
        if pageNumber not in self.accessHistory:
            self.accessHistory[pageNumber] = []
        
        self.accessHistory[pageNumber].append(self.timeCounter)
        
        if len(self.accessHistory[pageNumber]) > 10:
            self.accessHistory[pageNumber] = self.accessHistory[pageNumber][-5:]
    
    #обработка - переход в использованность
    def onPageLoad(self, pageNumber: int):
        self.onPageAccess(pageNumber)
    
    #сброс состояния
    def reset(self):
        self.accessHistory.clear()
        self.timeCounter = time.time()
    
    #информация
    def __str__(self) -> str:
        return f"WorkingSet(T={self.window_size}, история: {len(self.accessHistory)} стр.)"


@dataclass #Алгоритм WSClock (Clock+Working Set)
class WSClock(ReplaceAlg):
    tau: int = 10 #время жизни в рабочем наборе (тау из формулы в отчете в теории)
    clockHand: int = 0 #позиция стрелки - итератор
    referenceBits: Dict[int, bool] = field(default_factory=dict) #биты обращений - R
    lastAccessTimes: Dict[int, float] = field(default_factory=dict) #время последнего доступа
    pageList: List[int] = field(default_factory=list) #список страниц в порядке обхода
    
    #выбор жертвы - не использовалась и вне рабочего набора
    def selectVictim(self, presentPages: Set[int]) -> Optional[int]:
        if not self.pageList:
            return None
        
        currentTime = time.time()
        
        for _ in range(len(self.pageList) * 2):
            currentPage = self.pageList[self.clockHand]
            
            if currentPage in presentPages:
                lastAccess = self.lastAccessTimes.get(currentPage, 0)
                refBit = self.referenceBits.get(currentPage, False)
                
                if not refBit and (currentTime - lastAccess > self.tau):
                    return currentPage
                
                elif refBit:
                    self.referenceBits[currentPage] = False
            
            #перемещение стрелки
            self.clockHand = (self.clockHand + 1) % len(self.pageList)

        return self.pageList[self.clockHand] if self.pageList else None
    
    #обработка доступа - обновление бита обращений и времени последнего доступа
    def onPageAccess(self, pageNumber: int):
        self.referenceBits[pageNumber] = True
        self.lastAccessTimes[pageNumber] = time.time()
    
    #обработка загрузки - страница в список и отметка исполльзованности 
    def onPageLoad(self, pageNumber: int):
        if pageNumber not in self.pageList:
            self.pageList.append(pageNumber)
        self.onPageAccess(pageNumber)
    
    #сброс
    def reset(self):
        self.clockHand = 0
        self.referenceBits.clear()
        self.lastAccessTimes.clear()
        self.pageList.clear()
    
    #информация
    def __str__(self) -> str:
        return f"WSClock(τ={self.tau}, список: {len(self.pageList)} стр.)"