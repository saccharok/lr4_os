from dataclasses import dataclass, field
from typing import Optional, Dict, List
import time
from algs import ReplaceAlg, LRU, RR

@dataclass #запись в TLB
class TLBEntry:
    virtualPage: int #номер виртуальной страницы
    physicalFrame: int #номер физического фрейма
    valid: bool = True #флаг валидности записи
    referenced: bool = False #R
    modified: bool = False #M
    processId: int = 1 #id процесса
    loadTime: float = field(default_factory=time.time) #время загрузки
    
    #обновление последнего доступа к записи
    def updateAccessTime(self):
        self.loadTime = time.time()


@dataclass
class TLB:
    maxEntries: int = 8 #максимально записей
    replacementAlgorithm: ReplaceAlg = field(default_factory=LRU) #алгоритм замещения
    entries: Dict[int, TLBEntry] = field(default_factory=dict, init=False) #словарь записей TLB
    hitCount: int = field(default=0, init=False)   #кол-во попаданий
    missCount: int = field(default=0, init=False)  #кол-во промахов
    flushCount: int = field(default=0, init=False) #кол-во очисток
    
    #пост-инициализация
    def __post_init__(self):
        if self.maxEntries <= 0:
            raise ValueError("maxEntries должен быть положительным числом")
        
        if isinstance(self.replacementAlgorithm, type):
            self.replacementAlgorithm = self.replacementAlgorithm()

        algorithmName = self.replacementAlgorithm.getName()
        if algorithmName not in ["LRU", "RR"]:
            raise ValueError(f"TLB поддерживает только LRU и RR алгоритмы. Получен: {algorithmName}")
    
    #поиск трансляции ВС
    def lookup(self, virtualPage: int, updateStats: bool = True) -> Optional[int]:
        if virtualPage in self.entries:
            entry = self.entries[virtualPage]
            
            if entry.valid:
                entry.referenced = True
                entry.updateAccessTime()
                
                self.replacementAlgorithm.onPageAccess(virtualPage)
                
                if updateStats:
                    self.hitCount += 1
                
                return entry.physicalFrame

        if updateStats:
            self.missCount += 1
        return None
    
    #добавить/обновить запись
    def update(self, virtualPage: int, physicalFrame: int, 
               processId: int = 1, isWrite: bool = False) -> bool:
        if virtualPage in self.entries:
            
            entry = self.entries[virtualPage]
            entry.physicalFrame = physicalFrame
            entry.valid = True
            entry.processId = processId
            entry.referenced = True
            entry.modified = isWrite
            entry.updateAccessTime()
            
            self.replacementAlgorithm.onPageAccess(virtualPage)
        
        else:
            if len(self.entries) >= self.maxEntries:
                self.replacing()
                
            entry = TLBEntry(
                virtualPage=virtualPage,
                physicalFrame=physicalFrame,
                processId=processId,
                modified=isWrite,
                referenced=True
            )
            self.entries[virtualPage] = entry
            
            self.replacementAlgorithm.onPageLoad(virtualPage)
        
        return True
    
    #замещение одной записи
    def replacing(self):
        if not self.entries:
            return
        
        presentPages = set(self.entries.keys())
        
        victim = self.replacementAlgorithm.selectVictim(presentPages)
        
        if victim is not None and victim in self.entries:
            del self.entries[victim]
    
    #выбор алгоритма
    def setReplacementAlgorithm(self, algorithm: ReplaceAlg):
        algorithmName = algorithm.getName()
        if algorithmName not in ["LRU", "RR"]:
            raise ValueError(f"TLB поддерживает только LRU и RR алгоритмы. Получен: {algorithmName}")
        
        self.replacementAlgorithm = algorithm
        print(f"TLB: установлен алгоритм замещения {algorithmName}")
    
    #признать недействительной записи
    def invalidate(self, virtualPage: int) -> bool:
        if virtualPage in self.entries:
            self.entries[virtualPage].valid = False
            return True
        return False
    
    #признать недействительными все
    def invalidateAll(self, processId: Optional[int] = None):
        if processId is None:
            self.entries.clear()
        else:
            toRemove = [vpn for vpn, entry in self.entries.items() 
                       if entry.processId == processId]
            for vpn in toRemove:
                del self.entries[vpn]
        
        self.flushCount += 1
    
    #содержится ли запись в ВС
    def contains(self, virtualPage: int) -> bool:
        return virtualPage in self.entries
    
    #валидность записи для ВС
    def isValid(self, virtualPage: int) -> bool:
        if virtualPage in self.entries:
            return self.entries[virtualPage].valid
        return False
    
    #заполненность TLB
    def isFull(self) -> bool:
        return len(self.entries) >= self.maxEntries
    
    #пустота TLB
    def isEmpty(self) -> bool:
        return len(self.entries) == 0
    
    #процент попаданий
    def getHitRate(self) -> float:
        total = self.hitCount + self.missCount
        return (self.hitCount / total * 100.0) if total > 0 else 0.0
    
    #процент промахов 
    def getMissRate(self) -> float:
        total = self.hitCount + self.missCount
        return (self.missCount / total * 100.0) if total > 0 else 0.0
    
    #полная статистика TLB
    def getStatistics(self) -> Dict[str, any]:
        return {
            'hitCount': self.hitCount,
            'missCount': self.missCount,
            'hitRate': self.getHitRate(),
            'missRate': self.getMissRate(),
            'currentEntries': len(self.entries),
            'maxEntries': self.maxEntries,
            'usagePercent': (len(self.entries) / self.maxEntries * 100) if self.maxEntries > 0 else 0,
            'flushCount': self.flushCount,
            'replacementAlgorithm': self.replacementAlgorithm.getName()
        }
    
    #информация о записи
    def getEntryInfo(self, virtualPage: int) -> Optional[TLBEntry]:
        return self.entries.get(virtualPage)
    
    #информация о записях
    def getAllEntries(self) -> List[TLBEntry]:
        return list(self.entries.values())
    
    #записи для указанного процесса
    def getEntriesByProcess(self, processId: int) -> List[TLBEntry]:
        return [entry for entry in self.entries.values() 
                if entry.processId == processId]
    
    #очистка всех записей
    def clear(self):
        self.entries.clear()
        self.flushCount += 1
        self.replacementAlgorithm.reset()
    
    #сброс статистики 
    def resetStatistics(self):
        self.hitCount = 0
        self.missCount = 0
    
    #текущее состояние
    def printState(self, showDetails: bool = True):
        print("\n" + "="*60)
        print(f"TLB СОСТОЯНИЕ (записи: {len(self.entries)}/{self.maxEntries})")
        print(f"Алгоритм замещения: {self.replacementAlgorithm.getName()}")
        print(f"Hit rate: {self.getHitRate():.1f}% ({self.hitCount} hits, {self.missCount} misses)")
        print("="*60)
        
        if self.isEmpty():
            print("TLB пуст")
        elif showDetails:
            print("VPN -> Frame | Valid | R | M | PID | Возраст")
            print("-" * 60)
            
            currentTime = time.time()
            for vpn, entry in self.entries.items():
                age = currentTime - entry.loadTime
                valid = "V" if entry.valid else "I"
                ref = "R" if entry.referenced else "."
                mod = "M" if entry.modified else "."
                print(f"0x{vpn:04X} -> {entry.physicalFrame:3d} |   {valid}   | {ref} | {mod} | {entry.processId:3d} | {age:.2f}s")
        else:
            print(f"Записи: {len(self.entries)}")
            for vpn, entry in self.entries.items():
                print(f"  0x{vpn:04X} -> Frame {entry.physicalFrame}")
        
        print("="*60)
    
    #информация
    def __str__(self) -> str:
        return (f"TLB(size={self.maxEntries}, entries={len(self.entries)}, "
                f"hitRate={self.getHitRate():.1f}%, algorithm={self.replacementAlgorithm.getName()})")