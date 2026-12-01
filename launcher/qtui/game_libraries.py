"""Folder rail for the instance library, with native directory selection."""
from .i18n import tr
from pathlib import Path
from PySide6.QtCore import Qt,QRectF
from PySide6.QtGui import QPainter,QColor,QPen
from PySide6.QtWidgets import QWidget,QFileDialog,QInputDialog,QScrollArea
from .widgets import column,row,label,button,NavigationItem,control_accent
from .theme import config_for,surface_opacity,corner,appearance_values
from .choices import ActionMenu
from ..game_libraries import GameLibraries
from ..storage import directory_key


class LibraryItem(NavigationItem):
    def paintEvent(self,event):
        if self.isChecked():
            painter=QPainter(self);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            config=config_for(self);factor=surface_opacity(config);dark=appearance_values(config)['color_mode']=='dark'
            accent=QColor(control_accent(self))
            fill=QColor(accent);fill.setAlpha(round((38 if dark else 34)*factor))
            rim=QColor(accent);rim.setAlpha(round((48 if dark else 56)*factor))
            rect=QRectF(self.rect()).adjusted(10.5,2.5,-10.5,-2.5);radius=corner(self,8)
            painter.setPen(QPen(rim,1));painter.setBrush(fill);painter.drawRoundedRect(rect,radius,radius)
            pill_h=min(16.0,max(10.0,rect.height()-20.0))
            pill=QRectF(rect.left()+2.0,rect.center().y()-pill_h/2.0,2.5,pill_h)
            indicator=QColor(accent);indicator.setAlpha(round(220*factor))
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(indicator);painter.drawRoundedRect(pill,1.25,1.25)
            painter.end()
        super().paintEvent(event)


class LibraryRail(QWidget):
    def __init__(self,window):
        super().__init__();self.window=window;self.setFixedWidth(220);body=column(self,0,6)
        title=row(spacing=6);title.setContentsMargins(20,4,12,2);title.addWidget(label(tr('游戏文件夹'),'eyebrow'),1)
        add=button('',self.add,glyph='plus');add.setFixedSize(28,28);add.setStyleSheet('padding:0;');add.setToolTip(tr('添加游戏文件夹'));add.setAccessibleName(tr('添加游戏文件夹'));title.addWidget(add);body.addLayout(title)
        scroll=QScrollArea();scroll.setFrameShape(scroll.Shape.NoFrame);scroll.setWidgetResizable(True);body.addWidget(scroll,1)
        items=QWidget();listing=column(items,0,2);scroll.setWidget(items)
        current=directory_key(window.repo.game_dir);self.buttons={}
        for entry in window.game_libraries.entries():
            path=entry['path'];available=Path(path).is_dir();key=directory_key(path)
            item=LibraryItem(GameLibraries.title(entry),'folder',lambda p=path:window.switch_game_library(p),str(path) if available else tr('暂时不可用'))
            item.setChecked(key==current);item.setToolTip(str(path));item.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            item.customContextMenuRequested.connect(lambda point,p=path,w=item:self.context(w,point,p))
            listing.addWidget(item);self.buttons[key]=item
        listing.addStretch()
        footer=column(spacing=6);footer.setContentsMargins(12,6,12,2)
        footer.addWidget(button(tr('全部实例总览'),window.open_instance_overview,'soft','grid'))
        footer.addWidget(button(tr('添加游戏文件夹'),self.add,glyph='plus'))
        hint=label(tr('右键可重命名或移出列表'),'muted',True);hint.setContentsMargins(4,2,4,0);footer.addWidget(hint)
        body.addLayout(footer)

    def add(self):
        path=QFileDialog.getExistingDirectory(self,tr('添加游戏文件夹'),str(self.window.repo.game_dir))
        if path:self.window.add_game_library(path)

    def context(self,widget,point,path):
        menu=ActionMenu(self);menu.addAction(tr('打开文件夹'),lambda:self.window.open_folder(Path(path)))
        def rename():
            name,ok=QInputDialog.getText(self,tr('文件夹名称'),tr('列表中的显示名称（不会修改磁盘目录名）'))
            if ok:self.window.game_libraries.rename(path,name);self.window.build_sidebar('versions')
        menu.addAction(tr('重命名'),rename)
        action=menu.addAction(tr('从列表移除'),lambda:self.window.remove_game_library(path))
        action.setEnabled(directory_key(path)!=directory_key(self.window.repo.game_dir))
        menu.exec(widget.mapToGlobal(point))
