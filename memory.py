from dataclasses import dataclass, field
from typing import Optional, List, Dict, Set
import time

@dataclass #страничный фрейм
class FrameInfo:
    frameNumber: int  #номер фрейма в ФП
    virtualPage: Optional[int] = None  #номер ВС
    processId: Optional[int] = None  #id процесса владельца
    referenced: bool = False #R
    modified: bool = False #M
    loadTime: float = 0.0 #время загрузки страницы


@dataclass 
class Memory:
    
    frameCount: int = 256 #всего фреймов в памяти
    pageSize: int = 4096 #размер страницы - 4 КБ
    frames: List[FrameInfo] = field(init=False) #список фреймов
    usedFrames: int = field(default=0, init=False) #счетчик загруженных фреймов
    pageToFrame: Dict[int, int] = field(default_factory=dict, init=False) #словарь (виртуальная страница -> фрейм)
    
    #пост-инициализация
    def __post_init__(self):
        self.frames = [
            FrameInfo(frameNumber=i, loadTime=time.time())
            for i in range(self.frameCount)
        ]
    
    #выделение свободного фрейма под ВС
    def allocateFrame(self, virtualPage: int, processId: int = 1) -> Optional[int]:
        frameNum = self.findFreeFrame()
        if frameNum is None:
            return None
        
        self.frames[frameNum].virtualPage = virtualPage
        self.frames[frameNum].processId = processId
        self.frames[frameNum].referenced = True
        self.frames[frameNum].modified = False
        self.frames[frameNum].loadTime = time.time()
        
        self.pageToFrame[virtualPage] = frameNum
        
        self.usedFrames += 1
        return frameNum
    
    #освободить фрейм 
    def freeFrame(self, frameNum: int) -> bool:
        if not self.isValidFrame(frameNum):
            return False
        
        frame = self.frames[frameNum]
        if frame.virtualPage is None:
            return False
        
        if frame.virtualPage in self.pageToFrame:
            del self.pageToFrame[frame.virtualPage]
            
        frame.virtualPage = None
        frame.processId = None
        frame.referenced = False
        frame.modified = False
        
        self.usedFrames -= 1
        return True
    
    #найти свободный фрейм
    def findFreeFrame(self) -> Optional[int]:
        for frame in self.frames:
            if frame.virtualPage is None:
                return frame.frameNumber
        return None
    
    #обновление R и M
    def accessFrame(self, frameNum: int, isWrite: bool = False) -> bool:
        if not self.isValidFrame(frameNum):
            return False
        
        frame = self.frames[frameNum]
        if frame.virtualPage is None: 
            return False
        
        frame.referenced = True
        if isWrite:
            frame.modified = True
        
        return True
    
    #ВС из фрейма
    def getFrameContent(self, frameNum: int) -> Optional[int]:
        if not self.isValidFrame(frameNum):
            return None
        
        return self.frames[frameNum].virtualPage
    
    #фрейм с указанной ВС
    def getFrameByPage(self, virtualPage: int) -> Optional[int]:
        return self.pageToFrame.get(virtualPage)
    
    #проверка существования фрейма
    def isValidFrame(self, frameNum: int) -> bool:
        return 0 <= frameNum < self.frameCount
    
    #свободен ли фрейм
    def isFrameFree(self, frameNum: int) -> bool:
        if not self.isValidFrame(frameNum):
            return False
        
        return self.frames[frameNum].virtualPage is None
    
    #заполенность
    def isFull(self) -> bool:
        return self.usedFrames >= self.frameCount
    
    #пусты ли
    def isEmpty(self) -> bool:
        return self.usedFrames == 0
    
    #кол-во занятых фреймов
    def getUsedFrames(self) -> int:
        return self.usedFrames
    
    #кол-во свободных фреймов
    def getFreeFrames(self) -> int:
        return self.frameCount - self.usedFrames
    
    #процент использования памяти
    def getMemoryUsage(self) -> float:
        if self.frameCount == 0:
            return 0.0
        return (self.usedFrames / self.frameCount) * 100.0
    
    #номера страниц в памяти
    def getPresentPages(self) -> Set[int]:
        return set(self.pageToFrame.keys())
    
    #о фрейме
    def getFrameInfo(self, frameNum: int) -> Optional[FrameInfo]:
        if not self.isValidFrame(frameNum):
            return None
        return self.frames[frameNum]
    
    #список всех занятых фреймов
    def getFramesWithInfo(self) -> List[FrameInfo]:
        return [frame for frame in self.frames if frame.virtualPage is not None]
        
    #сброс состояния
    def reset(self):
        for frame in self.frames:
            frame.virtualPage = None
            frame.processId = None
            frame.referenced = False
            frame.modified = False
            frame.loadTime = time.time()
        
        self.pageToFrame.clear()
        self.usedFrames = 0
    
    #карта памяти
    def printMemoryMap(self, showAll: bool = False):
        print("\n" + "="*60)
        print(f"КАРТА ПАМЯТИ (использовано: {self.usedFrames}/{self.frameCount}, {self.getMemoryUsage():.1f}%)")
        print("="*60)
        
        if showAll:
            framesPerRow = 8
            for i in range(0, self.frameCount, framesPerRow):
                rowFrames = self.frames[i:i + framesPerRow]
                for frame in rowFrames:
                    if frame.virtualPage is not None:
                        status = "R" if frame.referenced else "."
                        status += "M" if frame.modified else "."
                        print(f"Frame {frame.frameNumber:3d}: VPN 0x{frame.virtualPage:04X} [{status}]", end="  ")
                    else:
                        print(f"Frame {frame.frameNumber:3d}: [СВОБОДЕН]", end="  ")
                print()
        else:
            # Показать только занятые фреймы
            occupied = [frame for frame in self.frames if frame.virtualPage is not None]
            if occupied:
                for frame in occupied:
                    status = "R" if frame.referenced else "."
                    status += "M" if frame.modified else "."
                    print(f"Frame {frame.frameNumber:3d}: VPN 0x{frame.virtualPage:04X} [{status}]")
            else:
                print("Память полностью свободна")
        
        print("="*60)
    
    #информация
    def __str__(self) -> str:
        return (f"Memory(frames={self.frameCount}, used={self.usedFrames}, "
                f"free={self.getFreeFrames()}, usage={self.getMemoryUsage():.1f}%)")