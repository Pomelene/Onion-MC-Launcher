"""Data pack management embedded in the current launcher window."""
from .i18n import tr
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QDialog,QFileDialog,QMessageBox,QScrollArea,QWidget,QLineEdit,QTreeWidgetItem
from shiboken6 import isValid
from .widgets import column,row,label,button,ContentRow,Empty,clear
from ..datapacks import scan,import_zip,remove


class WorldDataPacks(QDialog):
    def __init__(self,owner,vid,world):
        super().__init__(owner);self.owner=owner;self.repo=owner.repo;self.vid=vid
        self.folder=Path(world.dir)/'datapacks';self.generation=0
        self.navigation_title=tr('数据包 · ')+world.name;self.setWindowTitle(self.navigation_title)
        body=column(self,24,12);bar=row();bar.addWidget(button(tr('导入'),self.add,'soft','plus'))
        bar.addWidget(button(tr('下载'),self.search_online,glyph='download'))
        bar.addWidget(button(tr('打开目录'),self.open_folder,glyph='folder'));bar.addWidget(button(tr('刷新'),self.refresh,glyph='refresh'));self.query=QLineEdit();self.query.setPlaceholderText(tr('搜索数据包'));self.query.setClearButtonEnabled(True)
        bar.addWidget(self.query,1);body.addLayout(bar)
        self.rows=[]
        self.query.textChanged.connect(self.filter_rows)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        container=QWidget();self.results=column(container,0,0);self.results.addStretch();scroll.setWidget(container);body.addWidget(scroll,1)
        self.status=label('','muted');body.addWidget(self.status)
        self.refresh()

    def filter_rows(self):
        query=self.query.text().strip().casefold()
        matched=False
        for widget,text in self.rows:
            visible=query in text
            widget.setVisible(visible)
            matched=matched or visible
        self.status.setText(tr('没有匹配结果') if self.rows and not matched else '')

    def refresh(self):
        self.generation+=1;generation=self.generation;self.status.setText(tr('正在读取…'))
        def done(items):
            if not isValid(self) or generation!=self.generation:return
            self.rows.clear();clear(self.results);self.status.setText('')
            if not items:self.results.addWidget(Empty(tr('没有数据包'),'','package'));self.results.addStretch();return
            for entry in items:
                item=ContentRow(entry.path.name,entry.description,'package')
                item.action(tr('打开所在目录'),lambda:self.owner.open_folder(self.folder),'folder')
                item.action(tr('移入恢复中心'),lambda p=entry.path:self.remove(p),'trash','danger')
                self.results.addWidget(item)
                self.rows.append((item,(entry.path.name+' '+entry.description).casefold()))
            self.filter_rows();self.results.addStretch()
        self.owner.tasks.submit(lambda job:scan(self.folder),done,lambda error:self.owner.error(error) if isValid(self) else None)

    def open_folder(self):
        try:self.repo.assert_writable(self.folder);self.folder.mkdir(parents=True,exist_ok=True);self.owner.open_folder(self.folder)
        except Exception as error:self.owner.error(error)

    def add(self):
        path,_=QFileDialog.getOpenFileName(self,tr('导入数据包'),'',tr('ZIP 数据包 (*.zip)'))
        if not path:return
        def work(job):self.repo.assert_idle(self.vid);self.repo.assert_writable(self.folder/'probe');return import_zip(self.folder,Path(path))
        self.owner.task(tr('导入数据包'),work,lambda _:self.refresh() if isValid(self) else None,task_repo=self.repo,task_instance=self.vid)

    def search_online(self):
        try:game=self.repo.resolver.resolve(self.vid).game_version
        except Exception as error:self.owner.error(error);return
        self.owner.show_subpage(DataPackSearch(self.owner,self,game))

    def remove(self,path):
        if QMessageBox.question(self,tr('移除数据包'),tr('将 ')+path.name+tr(' 移入恢复中心？'))!=QMessageBox.StandardButton.Yes:return
        def work(job):self.repo.assert_idle(self.vid);self.repo.assert_writable(path);return remove(self.folder,path)
        self.owner.task(tr('移除数据包'),work,lambda _:self.refresh() if isValid(self) else None,task_repo=self.repo,task_instance=self.vid)


class DataPackSearch(QDialog):
    def __init__(self,owner,manager,game):
        super().__init__(owner);self.owner=owner;self.manager=manager;self.repo=manager.repo;self.game=game;self.request=0;self.page=0;self.total=0;self.active=True
        self.navigation_title=tr('下载数据包');self.setWindowTitle(self.navigation_title)
        body=column(self,24,12);bar=row();self.query=QLineEdit();self.query.setPlaceholderText(tr('搜索数据包'));bar.addWidget(self.query,1)
        bar.addWidget(button(tr('搜索'),lambda:self.search(0),'soft','search'));body.addLayout(bar)
        from .lists import FlatTreeWidget
        self.tree=FlatTreeWidget();self.tree.entities();body.addWidget(self.tree,1)
        footer=row();self.status=label('','muted');footer.addWidget(self.status,1)
        self.previous=button(tr('上一页'),lambda:self.search(self.page-1));self.next=button(tr('下一页'),lambda:self.search(self.page+1))
        footer.addWidget(self.previous);footer.addWidget(self.next);body.addLayout(footer)
        self.tree.itemDoubleClicked.connect(self.choose);self.query.returnPressed.connect(lambda:self.search(0))
        self.finished.connect(lambda _:setattr(self,'active',False));QTimer.singleShot(0,lambda:self.search(0))

    def search(self,page):
        from ..catalog import search
        self.request+=1;request=self.request;page=max(0,page);query=self.query.text().strip();self.status.setText(tr('正在搜索…'))
        self.previous.setEnabled(False);self.next.setEnabled(False)
        def done(data):
            if not self.active or not isValid(self) or request!=self.request:return
            from .lists import DETAIL_ROLE
            self.tree.clear();hits=data.get('hits') or [];self.total=int(data.get('total_hits') or 0);self.page=page
            for hit in hits:
                if not hit.get('project_id'):continue
                item=QTreeWidgetItem([hit.get('title') or hit.get('slug') or tr('数据包')])
                item.setData(0,DETAIL_ROLE,hit.get('description') or '');item.setData(0,Qt.ItemDataRole.UserRole,hit['project_id']);self.tree.addTopLevelItem(item)
            self.status.setText(tr('双击选择版本') if hits else tr('没有匹配结果'))
            self.previous.setEnabled(page>0);self.next.setEnabled((page+1)*20<self.total)
        def failed(error):
            if self.active and isValid(self) and request==self.request:self.status.setText(tr('搜索失败，可重试'))
        self.owner.tasks.submit(lambda job:search(self.repo.downloader,'datapack',query,self.game,limit=20,offset=page*20),done,failed,downloader=self.repo.downloader)

    def choose(self,item,column=0):
        from .project_versions import ProjectVersions
        project=item.data(0,Qt.ItemDataRole.UserRole)
        self.owner.show_subpage(ProjectVersions(self.owner,project,item.text(0),'datapack',self.game,'datapack',self.manager.vid,
                                               lambda release:self.install(project,release)))

    def install(self,project,release):
        from tempfile import TemporaryDirectory
        from ..catalog import versions,pick_version,download_version
        from ..download import DownloadCancelled
        repo,manager=self.repo,self.manager
        def work(job):
            repo.assert_idle(manager.vid);repo.assert_writable(manager.folder/'probe')
            chosen=pick_version([v for v in versions(repo.downloader,project) if v.get('id')==release],self.game,'datapack')
            if not chosen:raise ValueError(tr('该数据包版本与当前游戏不兼容'))
            cache=repo.cache_path('datapacks')
            cache.mkdir(parents=True,exist_ok=True)
            with TemporaryDirectory(dir=cache,prefix='download-') as tmp:
                job.emit(tr('正在下载数据包'));path=download_version(repo.downloader,chosen,Path(tmp))
                if job.cancel.is_set():raise DownloadCancelled(tr('下载已取消'))
                return import_zip(manager.folder,path)
        def done(path):
            self.owner.status.setText(tr('数据包已安装 · ')+path.name)
            if isValid(manager):manager.refresh()
        return self.owner.task(tr('安装数据包'),work,done,task_repo=repo,task_instance=manager.vid)
