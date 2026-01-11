from dataclasses import dataclass, field
from typing import List, Optional, Dict, Set, Tuple, Any
from algs import ReplaceAlg, FIFO, LRU, Clock, WorkingSet, WSClock, RR
from tlb import TLB
from memory import Memory
import time

@dataclass #запись в таблице
class PageTableEntry:
    frame_number: Optional[int] = None #номер фрейма для последнего уровня
    next_level: Optional[Dict[int, Any]] = None #следующий уровень таблицы
    valid: bool = False #бит присутствия
    referenced: bool = False #бит обращения (R)
    modified: bool = False #бит модификации (M)
    access_time: float = 0.0 #время последнего доступа
    load_time: float = 0.0 #время загрузки
    
    #указывает ли запись на фрейм
    def isLeaf(self) -> bool:
        return self.frame_number is not None


@dataclass #таблица страница
class MultiLevelPageTable:
    levels: int = 2 #кол-во уровней
    entries_per_level: int = 512 #записей на уровне
    root_table: Dict[int, PageTableEntry] = field(default_factory=dict, init=False) #корневая таблица
    page_size: int = 4096 #4KB
    
    def __post_init__(self):
        self.root_table = {}
    
    #преобразование в индексы
    def virtualToIndices(self, virtual_address: int) -> List[int]:
        indices = []
        addr = virtual_address
        
        bits_per_level = [9, 9] 
        remaining_bits = sum(bits_per_level)
        
        for bits in bits_per_level:
            shift = 12 + remaining_bits - bits
            index = (addr >> shift) & ((1 << bits) - 1)
            indices.append(index)
            remaining_bits -= bits
        
        return indices
    
    #записи таблицы страниц для виртуального алреса
    def getPageEntry(self, virtual_address: int, create: bool = False) -> Tuple[Optional[PageTableEntry], List[int]]:
        indices = self.virtualToIndices(virtual_address)
        current_table = self.root_table
        path = []
        
        for i, index in enumerate(indices):
            if index not in current_table:
                if not create:
                    return None, path 
                current_table[index] = PageTableEntry()
                if i < len(indices) - 1: 
                    current_table[index].next_level = {}
            
            entry = current_table[index]
            path.append((index, entry))
            
            if i == len(indices) - 1:
                return entry, path
            
            if entry.next_level is None and create:
                entry.next_level = {}
            current_table = entry.next_level
        
        return None, path
    
    #соответствие ВС физ фрейму
    def setPageEntry(self, virtual_address: int, frame_number: int) -> bool:
        entry, _ = self.getPageEntry(virtual_address, create=True)
        
        if entry:
            entry.frame_number = frame_number
            entry.valid = True
            entry.referenced = True
            entry.modified = False
            entry.load_time = time.time()
            entry.access_time = time.time()
            return True
        
        return False
    
    #инвалидация записи
    def invalidatePage(self, virtual_address: int) -> bool:
        entry, _ = self.getPageEntry(virtual_address, create=False)
        
        if entry and entry.valid:
            entry.valid = False
            return True
        
        return False
    
    #обновить биты доступа
    def updateAccess(self, virtual_address: int, is_write: bool = False) -> bool:
        entry, _ = self.getPageEntry(virtual_address, create=False)
        
        if entry and entry.valid:
            entry.referenced = True
            entry.access_time = time.time()
            if is_write:
                entry.modified = True
            return True
        
        return False
    
    #список валидных страниц
    def getValidPages(self) -> List[int]:
        valid_pages = []
        
        def traverse(table: Dict[int, PageTableEntry], base_index: int, level: int, bits_shift: int):
            for index, entry in table.items():
                current_index = base_index | (index << bits_shift)
                
                if level == self.levels - 1:
                    if entry.valid and entry.isLeaf():
                        vpn = current_index
                        valid_pages.append(vpn)
                else:
                    if entry.next_level:
                        traverse(entry.next_level, current_index, level + 1, bits_shift - 9)
        
        traverse(self.root_table, 0, 0, (self.levels - 1) * 9)
        return valid_pages
    
    #использование памяти таблицей
    def getMemoryUsage(self) -> Dict[str, int]:
        total_entries = 0
        valid_entries = 0
        levels_usage = [0] * self.levels
        
        #подсчет записей
        def countEntries(table: Dict[int, PageTableEntry], level: int):
            nonlocal total_entries, valid_entries
            total_entries += len(table)
            levels_usage[level] += len(table)
            
            for entry in table.values():
                if entry.valid:
                    valid_entries += 1
                if entry.next_level and level < self.levels - 1:
                    countEntries(entry.next_level, level + 1)
        
        countEntries(self.root_table, 0)
        
        return {
            'total_entries': total_entries,
            'valid_entries': valid_entries,
            'levels_usage': levels_usage,
            'memory_kb': (total_entries * 8) / 1024
        }
    
    #вывод структуры таблицы страниц
    def printStructure(self, max_depth: int = 2):
        print(f"\n{'='*60}")
        print(f"МНОГОУРОВНЕВАЯ ТАБЛИЦА СТРАНИЦ ({self.levels} уровня)")
        print(f"{'='*60}")
        
        def print_level(table: Dict[int, PageTableEntry], level: int, indent: str = ""):
            if level >= max_depth:
                print(f"{indent}... (еще {len(table)} записей)")
                return
            
            for index, entry in table.items():
                status = "V" if entry.valid else "I"
                status += "R" if entry.referenced else "."
                status += "M" if entry.modified else "."
                
                if entry.isLeaf():
                    frame_info = f"→ Frame {entry.frame_number}" if entry.frame_number is not None else "→ None"
                    print(f"{indent}Level {level}[{index}]: {status} {frame_info}")
                else:
                    print(f"{indent}Level {level}[{index}]: {status} [Table]")
                    if entry.next_level:
                        print_level(entry.next_level, level + 1, indent + "  ")
        
        print_level(self.root_table, 0)
        usage = self.getMemoryUsage()
        print(f"\nИспользование: {usage['valid_entries']}/{usage['total_entries']} записей")
        print(f"Занимаемая память: {usage['memory_kb']:.2f} KB")
        print(f"{'='*60}")


@dataclass #менеджер памяти
class MemoryManager:
    def __init__(self, physAlg: ReplaceAlg, virtAlg: ReplaceAlg):
        self.physMemAlgorithm = physAlg
        self.virtMemAlgorithm = virtAlg
        
        virtAlgName = self.virtMemAlgorithm.getName()
        if virtAlgName not in ["LRU", "RR"]:
            raise ValueError(f"TLB поддерживает только LRU и RR алгоритмы. Получен: {virtAlgName}")

        self.numPhysFrames = 8
        self.tlbSize = 4
        self.pageSize = 4096
        self.pageTableLevels = 2 

        self.physicalMemory = None
        self.tlb = None
        self.pageTable = None
        
        self.totalAccesses = 0
        self.tlbHits = 0
        self.tlbMisses = 0
        self.pageFaults = 0
        self.writebacks = 0
        self.pageTableWalks = 0  
        
        self.accessHistory = []

        self.initializeSystem()
    
    #инициализация компонентов
    def initializeSystem(self):
        self.physicalMemory = Memory(
            frameCount=self.numPhysFrames,
            pageSize=self.pageSize
        )

        self.tlb = TLB(
            maxEntries=self.tlbSize,
            replacementAlgorithm=self.virtMemAlgorithm
        )
        
        self.pageTable = MultiLevelPageTable(
            levels=self.pageTableLevels,
            entries_per_level=512,
            page_size=self.pageSize
        )

        self.physMemAlgorithm.reset()
        self.virtMemAlgorithm.reset()

        self.totalAccesses = 0
        self.tlbHits = 0
        self.tlbMisses = 0
        self.pageFaults = 0
        self.writebacks = 0
        self.pageTableWalks = 0
        self.accessHistory.clear()
        
        print(f"MemoryManager инициализирован:")
        print(f"  Физическая память: {self.numPhysFrames} фреймов")
        print(f"  TLB: {self.tlbSize} записей")
        print(f"  Таблица страниц: {self.pageTableLevels} уровня")
        print(f"  Алгоритм замещения страниц: {self.physMemAlgorithm.getName()}")
        print(f"  Алгоритм замещения TLB: {self.virtMemAlgorithm.getName()}")
    
    #конфигурация 
    def configureSystem(self, numFrames: int = None, tlbSize: int = None, 
                       pageSize: int = None, pageTableLevels: int = None):
        if numFrames is not None:
            self.numPhysFrames = numFrames
        if tlbSize is not None:
            self.tlbSize = tlbSize
        if pageSize is not None:
            self.pageSize = pageSize
        if pageTableLevels is not None:
            self.pageTableLevels = pageTableLevels
            
        self.initializeSystem()
    
    #обращение к виртуальной памяти
    def accessMemory(self, virtualAddress: int, isWrite: bool = False) -> Dict[str, Any]:
        self.totalAccesses += 1
        vpn = virtualAddress >> 12
        offset = virtualAddress & 0xFFF

        event = {
            'accessNum': self.totalAccesses,
            'virtualAddress': virtualAddress,  # сохраняем как число
            'virtualAddressStr': f"0x{virtualAddress:08X}",  # добавляем строковое представление
            'vpn': vpn,
            'offset': offset,
            'isWrite': isWrite,
            'tlbHit': False,
            'pageFault': False,
            'writeback': False,
            'victimPage': None,
            'loadedPage': vpn,
            'physicalFrame': None,
            'physicalAddress': None,
            'pageTableWalks': 0,
            'beforeState': self.getSystemState(),
        }
        
        physicalFrame = self.tlb.lookup(vpn, updateStats=False)
        
        if physicalFrame is not None:
            self.tlbHits += 1
            event['tlbHit'] = True
            event['physicalFrame'] = physicalFrame
            self.virtMemAlgorithm.onPageAccess(vpn)
            
            self.pageTable.updateAccess(virtualAddress, isWrite)
            
        else:
            self.tlbMisses += 1
            self.pageTableWalks += 1
            event['pageTableWalks'] = self.pageTableWalks
            
            page_entry, path = self.pageTable.getPageEntry(virtualAddress, create=False)
            
            if page_entry and page_entry.valid and page_entry.isLeaf():
                physicalFrame = page_entry.frame_number
                event['physicalFrame'] = physicalFrame
                
                self.pageTable.updateAccess(virtualAddress, isWrite)
                self.physicalMemory.accessFrame(physicalFrame, isWrite)
                
                self.tlb.update(vpn, physicalFrame, processId=1, isWrite=isWrite)
                
            else:
                self.pageFaults += 1
                event['pageFault'] = True
                
                freeFrame = self.findFreeFrame()
                
                if freeFrame is None:
                    victimVpn = self.handlePageReplacement()
                    
                    if victimVpn is not None:
                        event['victimPage'] = victimVpn
                        
                        victim_addr = victimVpn << 12
                        victim_entry, _ = self.pageTable.getPageEntry(victim_addr, create=False)
                        if victim_entry and victim_entry.valid:
                            freeFrame = victim_entry.frame_number
                            
                            if victim_entry.modified:
                                self.writebacks += 1
                                event['writeback'] = True
                                
                            self.pageTable.invalidatePage(victim_addr)
                            self.tlb.invalidate(victimVpn)
                            self.physicalMemory.freeFrame(freeFrame)
                            
                allocatedFrame = self.physicalMemory.allocateFrame(vpn, processId=1)
                if allocatedFrame is None:
                    allocatedFrame = freeFrame
                
                if allocatedFrame is None:
                    raise RuntimeError("Не удалось выделить фрейм")
                
                self.pageTable.setPageEntry(virtualAddress, allocatedFrame)
                if isWrite:
                    self.pageTable.updateAccess(virtualAddress, True)
                
                physicalFrame = allocatedFrame
                event['physicalFrame'] = physicalFrame
                
                self.physMemAlgorithm.onPageLoad(vpn)
                
                self.tlb.update(vpn, physicalFrame, processId=1, isWrite=isWrite)
                
            self.tlb.hitCount = self.tlbHits
            self.tlb.missCount = self.tlbMisses
            
        if self.isPageInMemory(vpn):
            self.physMemAlgorithm.onPageAccess(vpn)
            
        if physicalFrame is not None:
            physicalAddress = (physicalFrame << 12) | offset
            event['physicalAddress'] = f"0x{physicalAddress:08X}"

        event['afterState'] = self.getSystemState()
        self.accessHistory.append(event)
        
        if event['accessNum'] <= 5 or event['pageFault']:
            self.debugAccess(event, page_entry if 'page_entry' in locals() else None)
        
        return event
    
    #для тестирования вывод
    def debugAccess(self, event: Dict, page_entry: Optional[PageTableEntry]):
        vpn = event['vpn']
        # используем числовое представление адреса
        virtual_address_int = event['virtualAddress']  # это уже число
        indices = self.pageTable.virtualToIndices(virtual_address_int)
        
        if event['tlbHit']:
            print(f"Access #{event['accessNum']}: VPN {vpn} → TLB HIT → Frame {event['physicalFrame']}")
        elif event['pageFault']:
            print(f"Access #{event['accessNum']}: VPN {vpn} → TLB MISS → Page Table WALK {indices} → PAGE FAULT")
            if event['victimPage']:
                print(f"  Вытеснена VPN {event['victimPage']}")
        else:
            print(f"Access #{event['accessNum']}: VPN {vpn} → TLB MISS → Page Table WALK {indices} → Frame {event['physicalFrame']}")
    
    #есть ли в памяти страница
    def isPageInMemory(self, vpn: int) -> bool:
        virtual_address = vpn << 12
        entry, _ = self.pageTable.getPageEntry(virtual_address, create=False)
        return entry is not None and entry.valid and entry.isLeaf()
    
    #найти свободный фрейм в ФП
    def findFreeFrame(self) -> Optional[int]:
        return self.physicalMemory.findFreeFrame()
    
    #процесс замещения
    def handlePageReplacement(self) -> Optional[int]:
        present_pages = []
        
        #текущая
        def findPresentPages(table: Dict[int, PageTableEntry], level: int, base_index: int, bits_shift: int):
            for index, entry in table.items():
                current_index = base_index | (index << bits_shift)
                
                if level == self.pageTableLevels - 1:
                    if entry.valid and entry.isLeaf():
                        present_pages.append(current_index)
                else:
                    if entry.next_level:
                        findPresentPages(entry.next_level, level + 1, current_index, bits_shift - 9)
        
        findPresentPages(self.pageTable.root_table, 0, 0, (self.pageTableLevels - 1) * 9)
        
        if not present_pages:
            return None
        
        present_vpns = [vpn for vpn in present_pages]
        
        victim_vpn = self.physMemAlgorithm.selectVictim(set(present_vpns))
        
        return victim_vpn
    
    #страницы в памяти
    def getPresentPages(self) -> Set[int]:
        return set(self.pageTable.getValidPages())
    
    #текущее состоние 
    def getSystemState(self) -> Dict[str, Any]:
        memoryFrames = []
        for i in range(self.numPhysFrames):
            frameInfo = self.physicalMemory.getFrameInfo(i)
            if frameInfo and frameInfo.virtualPage is not None:
                memoryFrames.append({
                    'frame': i,
                    'vpn': frameInfo.virtualPage,
                    'R': frameInfo.referenced,
                    'M': frameInfo.modified
                })
            else:
                memoryFrames.append({
                    'frame': i,
                    'vpn': None,
                    'R': False,
                    'M': False
                })
                
        pageTableInfo = self.pageTable.getMemoryUsage()
        
        pageTableEntries = []
        valid_pages = self.pageTable.getValidPages()
        for vpn in valid_pages:
            virtual_address = vpn << 12
            entry, _ = self.pageTable.getPageEntry(virtual_address, create=False)
            if entry and entry.valid:
                pageTableEntries.append({
                    'vpn': vpn,
                    'frame': entry.frame_number,
                    'R': entry.referenced,
                    'M': entry.modified
                })
        
        tlbEntries = []
        for entry in self.tlb.getAllEntries():
            tlbEntries.append({
                'vpn': entry.virtualPage,
                'frame': entry.physicalFrame,
                'R': entry.referenced,
                'M': entry.modified,
                'valid': entry.valid
            })
        
        return {
            'memoryFrames': memoryFrames,
            'pageTable': pageTableEntries,
            'pageTableInfo': pageTableInfo,
            'tlbEntries': tlbEntries,
            'stats': self.getStatistics(),
            'algorithmStates': {
                'physMem': str(self.physMemAlgorithm),
                'virtMem': str(self.virtMemAlgorithm)
            }
        }
    
    #статистика!!!
    def getStatistics(self) -> Dict[str, Any]:
        total = self.totalAccesses
        
        tlbHitRate = (self.tlbHits / total * 100) if total > 0 else 0
        pageFaultRate = (self.pageFaults / total * 100) if total > 0 else 0
        tlbUsage = (len(self.tlb.entries) / self.tlb.maxEntries * 100) if self.tlb.maxEntries > 0 else 0
        
        pageTableInfo = self.pageTable.getMemoryUsage()
        
        return {
            'totalAccesses': self.totalAccesses,
            'tlbHits': self.tlbHits,
            'tlbMisses': self.tlbMisses,
            'tlbHitRate': f"{tlbHitRate:.2f}%",
            'pageFaults': self.pageFaults,
            'pageFaultRate': f"{pageFaultRate:.2f}%",
            'writebacks': self.writebacks,
            'pageTableWalks': self.pageTableWalks,
            'memoryUsage': f"{self.physicalMemory.getMemoryUsage():.1f}%",
            'tlbUsage': f"{tlbUsage:.1f}%",
            'pageTableMemory': f"{pageTableInfo['memory_kb']:.2f} KB",
            'pageTableEntries': f"{pageTableInfo['valid_entries']}/{pageTableInfo['total_entries']}",
            'freeFrames': self.physicalMemory.getFreeFrames(),
            'usedFrames': self.physicalMemory.getUsedFrames(),
            'totalFrames': self.numPhysFrames
        }
    
    def getAccessHistory(self) -> List[Dict[str, Any]]:
        return self.accessHistory
    
    def getLastAccess(self) -> Optional[Dict[str, Any]]:
        return self.accessHistory[-1] if self.accessHistory else None
    
    def getMemoryInfo(self) -> Dict[str, Any]:
        pageTableInfo = self.pageTable.getMemoryUsage()
        
        return {
            'physicalMemory': {
                'totalFrames': self.numPhysFrames,
                'usedFrames': self.physicalMemory.getUsedFrames(),
                'freeFrames': self.physicalMemory.getFreeFrames(),
                'usagePercent': self.physicalMemory.getMemoryUsage()
            },
            'tlb': {
                'maxEntries': self.tlbSize,
                'currentEntries': len(self.tlb.entries),
                'usagePercent': (len(self.tlb.entries) / self.tlbSize * 100) if self.tlbSize > 0 else 0
            },
            'pageTable': {
                'levels': self.pageTableLevels,
                'totalEntries': pageTableInfo['total_entries'],
                'validEntries': pageTableInfo['valid_entries'],
                'memoryKB': pageTableInfo['memory_kb'],
                'pagesInMemory': len(self.pageTable.getValidPages())
            }
        }
    #статистика все

    #сброс
    def resetSystem(self):
        self.initializeSystem()
        print("Система управления памятью сброшена.")
    
    #старт обращений
    def runSequence(self, sequence: List[Tuple[int, bool]]):
        print(f"\nЗапуск последовательности ({len(sequence)} обращений):")
        print("-" * 70)

        self.pageTable.printStructure(max_depth=1)
        
        results = []
        for addr, isWrite in sequence:
            result = self.accessMemory(addr, isWrite)
            results.append(result)

            vpn = result['vpn']
            indices = self.pageTable.virtualToIndices(addr)
            
            if result['tlbHit']:
                print(f"0x{addr:08X} (VPN {vpn}): TLB HIT → Frame {result['physicalFrame']}")
            else:
                if result['pageFault']:
                    msg = f"0x{addr:08X} (VPN {vpn}): TLB MISS → Table Walk {indices} → PAGE FAULT"
                    if result['victimPage'] is not None:
                        msg += f", вытеснена VPN {result['victimPage']:04X}"
                    if result['writeback']:
                        msg += " [Writeback]"
                    print(msg)
                else:
                    print(f"0x{addr:08X} (VPN {vpn}): TLB MISS → Table Walk {indices} → Frame {result['physicalFrame']}")
        
        print("-" * 70)
        
        self.pageTable.printStructure(max_depth=1)
        
        stats = self.getStatistics()
        print(f"\nСтатистика после {len(sequence)} обращений:")
        print(f"  TLB Hit Rate: {stats['tlbHitRate']}")
        print(f"  Page Fault Rate: {stats['pageFaultRate']}")
        print(f"  Page Table Walks: {stats['pageTableWalks']}")
        print(f"  Таблица страниц: {stats['pageTableEntries']} записей ({stats['pageTableMemory']})")
        
        return results
    
    #состояние
    def printState(self):
        stats = self.getStatistics()
        
        print("\n" + "="*80)
        print("СОСТОЯНИЕ СИСТЕМЫ УПРАВЛЕНИЯ ПАМЯТЬЮ (Многоуровневая таблица страниц)")
        print("="*80)
        
        print(f"\nСтатистика:")
        print(f"  Всего обращений: {stats['totalAccesses']}")
        print(f"  TLB: {stats['tlbHits']} hits, {stats['tlbMisses']} misses ({stats['tlbHitRate']})")
        print(f"  Page faults: {stats['pageFaults']} ({stats['pageFaultRate']})")
        print(f"  Page Table Walks: {stats['pageTableWalks']}")
        print(f"  Writebacks: {stats['writebacks']}")
        print(f"  Использование памяти: {stats['memoryUsage']}")
        print(f"  Таблица страниц: {stats['pageTableEntries']} записей, {stats['pageTableMemory']}")
        
        print(f"\nАлгоритмы:")
        print(f"  Замещение страниц: {self.physMemAlgorithm}")
        print(f"  Замещение TLB: {self.virtMemAlgorithm}")
        
        pageTableInfo = self.pageTable.getMemoryUsage()
        print(f"\nТаблица страниц ({self.pageTableLevels} уровня):")
        for level, count in enumerate(pageTableInfo['levels_usage']):
            print(f"  Уровень {level}: {count} записей")
        
        print("="*80)