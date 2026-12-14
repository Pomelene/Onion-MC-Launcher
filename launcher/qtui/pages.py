"""Qt pages delegate filesystem, network and installation work to existing services."""
from .i18n import tr
from .lists import FlatTreeWidget as QTreeWidget, DETAIL_ROLE, META_ROLE

from pathlib import Path
from .choices import ChoiceComboBox,ActionMenu
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QDesktopServices,QIcon
from PySide6.QtWidgets import (QWidget,QLineEdit,QComboBox,QFormLayout,QCheckBox,QSpinBox,QHeaderView,
    QTabWidget,QFileDialog,QMessageBox,QDialog,QTreeWidgetItem,QMenu)
from .widgets import Page,Card,Empty,HomeCanvas,ContentRow,WelcomeLine,label,button,column,row,clear,icon,favorite_button,icon_button,menu_button


class Pages:
    def build_home(self):
        body=self.page('home');canvas=HomeCanvas(self.config_obj.get('background_image') or '',config=self.config_obj)
        self.home_canvas=canvas
        overlay=column(canvas,0,12);overlay.setContentsMargins(44,32,36,36)
        hero=column(spacing=8)
        self.welcome_large=WelcomeLine(True);self.welcome_small=WelcomeLine()
        hero.addWidget(self.welcome_large);hero.addWidget(self.welcome_small);self.update_home_welcome()
        overlay.addSpacing(32);overlay.addLayout(hero);overlay.addStretch()
        bottom=row(spacing=16);bottom.addStretch()
        from .launch_control import LaunchControl
        start=LaunchControl(self.launch_selected,self.quick_select)
        self.launch_button=start.launch;self.quick_button=start.quick;bottom.addWidget(start)
        overlay.addLayout(bottom);body.addWidget(canvas,1);self.update_selection()

    def update_home_welcome(self,settings=None):
        if not hasattr(self,'welcome_large'):return
        settings=settings if settings is not None else self.config_obj
        custom=settings.get('custom_home_welcome')
        large=(settings.get('home_welcome_large') or '') if custom else ''
        small=(settings.get('home_welcome_small') or '') if custom else ''
        for widget,text in ((self.welcome_large,large),(self.welcome_small,small)):
            widget.setText(text);widget.setVisible(bool(text))

    def open_appearance(self):
        self.navigate('settings');self.open_settings_tab(self.settings_editor.tab_names[tr('外观')])

    def build_instance(self):
        vid=self.selected_version
        if not vid:
            self.logs.setParent(None);self.instance_context='';self.instance_editor=None
            body=self.page('instance');body.setContentsMargins(24,20,24,20)
            body.addWidget(Empty(tr('尚未选择游戏实例'),tr('从实例列表选择已有游戏，或前往下载添加版本。'),'grid',tr('选择实例'),lambda:self.navigate('versions')));return
        if self.instance_context!=vid:
            from .workspace import InstanceWorkspace
            self.logs.setParent(None)
            for key in ('mods','worlds','logs'):self.page_seq[key]=self.page_seq.get(key,0)+1
            body=self.page('instance');self.instance_workspace=InstanceWorkspace(self,vid);body.addWidget(self.instance_workspace,1)
            self.instance_context=vid;self.instance_editor=self.instance_workspace.editor
        self.instance_workspace.open_tab(self.instance_tab)

    def build_versions(self):
        body=self.page('versions')
        toolbar=row();query=QLineEdit();self.library_search=query;query.setPlaceholderText(tr('搜索实例'));query.setClearButtonEnabled(True);query.setText(getattr(self,'library_query',''));toolbar.addWidget(query,1)
        kinds=ChoiceComboBox();kinds.addItems([tr('全部类型'),tr('原版'),'Fabric','Forge','NeoForge','Quilt','OptiFine','Legacy Fabric','LiteLoader']);kinds.setCurrentIndex(getattr(self,'library_kind',0))
        sort=ChoiceComboBox();sort.addItems([tr('名称排序'),tr('最近游玩'),tr('游玩时长')]);sort.setCurrentIndex(getattr(self,'library_sort',0))
        toolbar.addWidget(button(tr('安装'),self.install_dialog,'primary','plus'));toolbar.addWidget(menu_button(lambda:[(tr('导入整合包'),self.import_modpack),(tr('新建实例'),self.create_instance),(tr('恢复已移除文件'),self.recovery)]));body.addLayout(toolbar)
        filters=row();favorites=ChoiceComboBox();favorites.addItems([tr('全部实例'),tr('仅收藏')]);favorites.setCurrentIndex(int(getattr(self,'library_favorites_only',False)));self.library_favorites=favorites
        tags=ChoiceComboBox();tags.addItem(tr('全部标签'),'')
        for tag in sorted({tag for vid in self.versions for tag in self.instances.get(vid).tags},key=str.casefold):tags.addItem(tag,tag)
        tags.setCurrentIndex(max(0,tags.findData(getattr(self,'library_tag',''))));self.library_tags=tags
        for selector in (kinds, favorites, tags, sort):
            selector.setMinimumWidth(80)
            selector.setMaximumWidth(180)
        filters.addWidget(kinds)
        filters.addWidget(favorites)
        filters.addWidget(tags)
        tags.setVisible(tags.count() > 1)
        filters.addStretch()
        filters.addWidget(sort)
        filters.addWidget(icon_button(tr('刷新实例'), self.reload_versions, 'refresh'))
        body.addLayout(filters)
        tree = self.version_tree = QTreeWidget()
        tree.instance_rows(2)
        tree.setMinimumHeight(180)
        body.addWidget(tree, 1)
        summary=label('','muted');summary.hide();body.addWidget(summary)
        def render():
            self.library_query=query.text();self.library_kind=kinds.currentIndex();self.library_sort=sort.currentIndex();tree.clear();text=query.text().strip().lower()
            self.library_favorites_only=bool(favorites.currentIndex());self.library_tag=tags.currentData() or ''
            matches = []
            for vid in self.versions:
                if self.library_kind and tr(self.kinds.get(vid, '原版')) != kinds.currentText():
                    continue
                meta = self.instances.get(vid)
                if self.library_favorites_only and not meta.favorite:
                    continue
                if self.library_tag and self.library_tag not in meta.tags:
                    continue
                if text:
                    fields = (vid, self.base_versions.get(vid, ''), meta.display_name, meta.group, *meta.tags)
                    if text not in ' '.join(fields).lower():
                        continue
                matches.append((vid, meta))
            def sort_key(pair):
                meta = pair[1]
                if self.library_sort == 1:
                    return meta.last_played
                if self.library_sort == 2:
                    return meta.play_seconds
                return meta.display_name.casefold()
            matches.sort(key=sort_key, reverse=bool(self.library_sort))
            matches.sort(key=lambda pair: not pair[1].favorite)
            for vid, meta in matches:
                detail=' · '.join(v for v in (self.base_versions.get(vid,''),tr(self.kinds.get(vid,'原版')),meta.group if meta.group != '默认' else '',*meta.tags) if v)
                item=QTreeWidgetItem([meta.display_name,'','']);item.setData(0,DETAIL_ROLE,detail);item.setData(0,Qt.ItemDataRole.UserRole,vid);item.setToolTip(0,vid+'\n'+detail+'\n'+meta.last_played_text())
                if meta.icon:
                    icon_path=Path(meta.icon);icon_path=icon_path if icon_path.is_absolute() else self.root/icon_path
                    item.setIcon(0,QIcon(str(icon_path)))
                tree.addTopLevelItem(item)
                def mark(checked,version=vid):
                    try:self.instances.update(version,favorite=checked)
                    except Exception as error:self.error(error)
                    render()
                star = favorite_button(meta.favorite, mark)
                manage_button = icon_button(tr('管理实例'), lambda version=vid: self.instance_settings(version), 'settings')
                for column, control in enumerate((star, manage_button), start=1):
                    tree.set_instance_action(item, column, control)
                if vid==self.selected_version:tree.setCurrentItem(item)
            summary.setText(tr('没有匹配的实例'));summary.setVisible(not matches)
        tree.setToolTip(tr('单击选择，双击返回首页；右键管理实例'))
        def chosen():
            item=tree.currentItem();return item.data(0,Qt.ItemDataRole.UserRole) if item else ''
        def select_home(*args):
            if chosen() and self.set_selected(chosen(),refresh_page=False):self.navigate('home')
        def manage():
            if chosen():self.instance_settings(chosen())
        tree.itemClicked.connect(lambda item,column:self.set_selected(item.data(0,Qt.ItemDataRole.UserRole),refresh_page=False))
        tree.itemDoubleClicked.connect(select_home)
        def context(point):
            item=tree.itemAt(point)
            if not item:return
            tree.setCurrentItem(item);vid=chosen();menu=ActionMenu(tree)
            def favorite():self.instances.update(vid,favorite=not self.instances.get(vid).favorite);render()
            def tags():
                from PySide6.QtWidgets import QInputDialog
                value,ok=QInputDialog.getText(self,tr('实例标签'),tr('多个标签用逗号分隔'),text=', '.join(self.instances.get(vid).tags))
                if ok:self.instances.update(vid,tags=value);self.build_versions()
            menu.addAction(tr('取消收藏') if self.instances.get(vid).favorite else tr('收藏实例'),favorite);menu.addAction(tr('编辑标签'),tags);menu.addSeparator()
            for title,callback in [(tr('选择并返回首页'),select_home),(tr('重命名实例'),lambda:self.rename_instance(vid)),(tr('复制实例'),lambda:self.clone_instance(vid)),(tr('选择图标'),lambda:self.set_instance_icon(vid)),(tr('恢复默认图标'),lambda:self.reset_instance_icon(vid)),(tr('管理实例'),lambda:self.instance_settings(vid)),(tr('启动游戏'),lambda:self.launch_version_id(vid)),(tr('打开目录'),lambda:self.open_folder(self.repo.run_dir(vid))),(tr('导出整合包'),lambda:self.export_modpack(vid)),(tr('移入恢复中心'),lambda:self.delete_version(vid))]:menu.addAction(title,callback)
            menu.exec(tree.viewport().mapToGlobal(point))
        tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu);tree.customContextMenuRequested.connect(context)
        query.textChanged.connect(render);kinds.currentIndexChanged.connect(render);sort.currentIndexChanged.connect(render);favorites.currentIndexChanged.connect(render);tags.currentIndexChanged.connect(render);render()

    def build_about(self):
        body=self.page('about')
        card=Card('Onion Minecraft Launcher',tr('免费、开源、公益的 Minecraft Java 版启动器。'))
        card.body.addWidget(label(tr('版本 ')+self.config_obj.get('launcher_version'),'muted'))
        card.body.addSpacing(8)
        card.body.addWidget(label(tr('Onion 启动器参考 HMCL、Axolotl（美西螈）等启动器的开源实现与交互设计进行重构，使用 Python 与 Qt 实现。感谢这些项目的开发者及开源社区的贡献。'),'',True))
        card.body.addWidget(label(tr('本项目自有代码基于 MIT 协议开源。第三方组件遵循各自的开源协议。'),'muted',True))
        source=row();source.addWidget(button(tr('查看源代码'),lambda:QDesktopServices.openUrl(QUrl('https://github.com/Pomelene/Onion-MC-Launcher')),'soft','github'));source.addStretch()
        card.body.addLayout(source);body.addWidget(card)
        body.addStretch()
        footer=row();notice=label(tr('Minecraft 为 Mojang / Microsoft 的商标，本项目与其无隶属关系。'),'muted',True)
        footer.addWidget(notice,1)
        footer.addWidget(button(tr('反馈问题'),lambda:QDesktopServices.openUrl(QUrl('https://github.com/Pomelene/Onion-MC-Launcher/issues')),'soft','feedback'))
        body.addLayout(footer)

    def launch_version_id(self,vid):
        if self.set_selected(vid):self.launch_selected()

    def build_download(self):
        from .browser import ContentBrowser
        from .i18n import get_locale
        kind=getattr(self,'download_kind','mod');page=self.page_map['download']
        if not hasattr(self,'download_browsers'):self.download_browsers={}
        while page.body.count():
            item=page.body.takeAt(0)
            if item.widget():item.widget().setParent(None)
        if kind=='tasks':
            from .task_center import TaskCenter
            if hasattr(self,'download_tasks') and getattr(self.download_tasks,'ui_locale',None)!=get_locale():
                self.download_tasks.deleteLater();del self.download_tasks
            if not hasattr(self,'download_tasks'):
                self.download_tasks=TaskCenter(self);self.download_tasks.layout().setContentsMargins(24,20,24,20)
                self.download_tasks.ui_locale=get_locale()
            page.body.addWidget(self.download_tasks);self.download_tasks.show();self.download_tasks.refresh();return
        browser=self.download_browsers.get(kind)
        if browser is None or browser.repo is not self.repo or browser.ui_locale!=get_locale():
            if browser is not None:browser.request_id+=1;browser.deleteLater()
            browser=ContentBrowser(self,kind);self.download_browsers[kind]=browser
        else:browser.sync_target()
        page.body.addWidget(browser,1);browser.show();self.download_browser=browser

    def open_content_download(self,kind):
        self.download_kind={'mods':'mod','resourcepacks':'resourcepack','shaderpacks':'shader'}[kind];self.navigate('download')

    def choose_project_version(self,project_id,title,kind,game,loader,vid):
        from .project_versions import ProjectVersions
        from ..catalog import target_compatibility
        from ..version import VersionNotFound
        if not vid and kind!='modpack':
            self.error(tr('请先选择一个游戏实例。'));return
        try:
            game,loader=target_compatibility(self.repo,kind,vid,game,loader)
        except (VersionNotFound,ValueError,OSError) as error:
            self.error(error);return
        if self.current_page!='download' or getattr(self,'download_kind','mod')!=kind:self.choose_download_kind(kind)
        self.show_subpage(ProjectVersions(self,project_id,title,kind,game,loader,vid))

    def load_catalog_icon(self,item,url):
        from collections import OrderedDict
        from shiboken6 import isValid
        if not url.startswith('https://'):return
        if not hasattr(self,'catalog_icons'):self.catalog_icons=OrderedDict()
        if url in self.catalog_icons:
            self.catalog_icons.move_to_end(url);item.set_artwork(self.catalog_icons[url]);return
        def work(job):
            from ..network import secure_open
            from .content_icons import MAX_ICON_BYTES
            if job.cancel.is_set():return b''
            from urllib.request import Request
            with secure_open(Request(url,headers={'User-Agent':'OnionMinecraftLauncher'}),timeout=8) as response:data=response.read(MAX_ICON_BYTES+1)
            return data if len(data)<=MAX_ICON_BYTES else b''
        def done(data):
            if data and len(data)<=128*1024:
                self.catalog_icons[url]=data
                if len(self.catalog_icons)>48:self.catalog_icons.popitem(last=False)
            if data and isValid(item):item.set_artwork(data)
        job=self.tasks.submit(work,done,lambda error:None,artwork=True)
        item.destroyed.connect(job.cancel_job)

    def install_project(self,project_id,kind,game,loader,version_id=None,release_id=None,*,release_entry=None,reviewed_plan=None,project_title=''):
        vid=self.selected_version if version_id is None else version_id
        if not vid and kind!='modpack':self.error(tr('请先选择一个游戏实例。'));return
        repo=self.repo;run=repo.run_dir(vid) if vid else repo.game_dir
        def work(job):
            if reviewed_plan is not None:
                from ..mod_updates import install_catalog_plan
                install_catalog_plan(repo,vid,reviewed_plan,job)
                return None
            from ..catalog import versions,pick_version,download_version,target_compatibility
            if vid and kind!='modpack':repo.assert_idle(vid)
            target=repo.cache_path('modpacks') if kind=='modpack' else run/{'mod':'mods','resourcepack':'resourcepacks','shader':'shaderpacks'}[kind];repo.assert_writable(target)
            available=([release_entry] if release_entry is not None else
                       versions(repo.downloader,project_id,self.config_obj.get('curseforge_api_key')))
            if release_id is not None:available=[v for v in available if v.get('id')==release_id]
            target_game,target_loader=target_compatibility(repo,kind,vid,game,loader)
            chosen=pick_version(available,target_game,target_loader)
            if not chosen:raise RuntimeError(tr('没有适配当前版本或加载器的文件。'))
            if kind=='mod':
                if str(project_id).startswith('cf:'):
                    from ..curseforge import resolve_required_versions
                    from ..mod_updates import install_selected
                    selected=resolve_required_versions(repo.downloader,self.config_obj.get('curseforge_api_key'),chosen,target_game,target_loader,job)
                    install_selected(repo,vid,[{'latest':v} for v in selected],job);return None
                from ..mod_plan import build_plan
                from ..mod_updates import install_selected
                plan=build_plan(repo.downloader,target,[chosen],target_game,target_loader,job)
                selected=[dict(path=target/e['old'] if e['old'] else None,latest=e['version'],old_sha1=plan['before'].get(e['old'],'')) for e in plan['entries'] if e['action']!='保留']
                install_selected(repo,vid,selected,job);return None
            target.mkdir(parents=True,exist_ok=True);job.emit(tr('正在下载项目文件'));path=download_version(repo.downloader,chosen,target)
            if kind=='modpack':
                from ..modpack import import_modpack
                return import_modpack(repo,path,job.emit,lambda a,b:job.emit((a,b)))
            return None
        def start():
            if self.repo is not repo:self.error(tr('游戏目录已切换，请回到原目录重新安装'));return
            title=tr('安装内容')+(' · '+project_title if project_title else '')
            return self.task(title,work,lambda installed:self.installed(installed) if installed else self.status.setText(tr('内容已安装')),retry=start if reviewed_plan is None else None,task_repo=repo,task_instance=vid)
        return start()

    def build_mods(self,content_kind='mods'):
        body=self.page('mods');seq=self.page_seq['mods'];vid=self.selected_version
        if not vid:body.addWidget(Empty(tr('先选择一个游戏实例'),tr('所有内容都按实例独立管理。'),'grid',tr('选择实例'),lambda:self.navigate('versions')));return
        tabs=row();kind=ChoiceComboBox()
        for title,key in [(tr('模组'),'mods'),(tr('资源包'),'resourcepacks'),(tr('光影'),'shaderpacks')]:kind.addItem(title,key)
        kind.setCurrentIndex(max(0,kind.findData(content_kind)));kind.hide()
        if content_kind=='mods':
            tabs.addWidget(button(tr('检查并更新'),lambda:self.update_mods(vid),glyph='refresh'))
        tabs.addWidget(button(tr('打开目录'),lambda:self.open_folder(self.repo.run_dir(vid)/content_kind),glyph='folder'));tabs.addWidget(button(tr('搜索安装'),lambda:self.open_content_download(content_kind),'soft','search'));body.addLayout(tabs)
        query=QLineEdit();query.setPlaceholderText(tr('搜索'));tabs.addWidget(query,1)
        holder=QWidget();results=column(holder,0,4);body.addWidget(holder)
        from PySide6.QtCore import QTimer
        from shiboken6 import isValid
        repo = self.repo
        visible_rows = []
        scan_job = None
        pending_icons = set()
        def cancel_pending(*_):
            if scan_job:
                scan_job.cancel_job()
            for task in pending_icons:
                task.cancel_job()
        holder.destroyed.connect(cancel_pending)
        self.cancel_content_scan = cancel_pending
        def filter_rows():
            text=query.text().strip().casefold()
            for widget,content,_state in visible_rows:widget.setVisible(text in content)
        query.textChanged.connect(filter_rows)
        def batch(enabled):
            selected=[state[0] for widget,_content,state in visible_rows if not widget.isHidden() and state[0].enabled!=enabled]
            if not selected:self.status.setText(tr('没有需要修改的模组'));return
            verb=tr('启用') if enabled else tr('停用')
            if QMessageBox.question(self,tr('批量')+verb,f"{verb}{tr('当前搜索结果中的 ')}{len(selected)}{tr(' 个模组？')}")!=QMessageBox.StandardButton.Yes:return
            repo=self.repo
            def work(job):
                from ..mods import set_mods_enabled
                repo.assert_idle(vid)
                for info in selected:repo.assert_writable(info.path)
                return set_mods_enabled(selected,enabled,job.cancel)
            self.task(tr('批量')+verb+tr('模组'),work,lambda count:(self.status.setText(f"{tr('已')}{verb} {count}{tr(' 个模组')}"),refresh()),task_repo=repo,task_instance=vid)
        if content_kind == 'mods':
            batch_control = menu_button(lambda: [(tr('启用搜索结果'), lambda: batch(True)),
                                                (tr('停用搜索结果'), lambda: batch(False))], tr('批量操作'))
            tabs.addWidget(batch_control)
        def refresh():
            nonlocal scan_job
            cancel_pending()
            if content_kind == 'mods':
                batch_control.setEnabled(False)
            key=kind.currentData();path=repo.run_dir(vid)/key;clear(results);visible_rows.clear()
            results.addWidget(label(tr('正在读取内容…'),'muted'))
            def scan(job):
                from ..mods import scan_mods,scan_resourcepacks,scan_shaderpacks
                if key == 'mods':
                    items = scan_mods(path, cancel=job.cancel)
                else:
                    items = (scan_resourcepacks if key == 'resourcepacks' else scan_shaderpacks)(path)
                items.sort(key=lambda i:(i.name.casefold(),i.path.name.casefold(),i.path.name))
                return [(info, info.size_text) for info in items if not job.cancel.is_set()]

            def current():
                return (submitted is scan_job and not submitted.cancel.is_set() and isValid(holder)
                        and self.page_seq.get('mods') == seq and repo is self.repo)

            def load_icons(icons):
                paths = [path for _, path in icons]
                def read(job):
                    from .content_icons import read_content_icon
                    for index, source in enumerate(paths):
                        if job.cancel.is_set():
                            break
                        data = read_content_icon(source)
                        if data:
                            job.emit((index, data))
                def apply_icon(result):
                    index, data = result
                    widget = icons[index][0]
                    if current() and isValid(widget):
                        widget.set_artwork(data)
                def finished(_):
                    pending_icons.discard(task)
                task = self.tasks.submit(read, finished, finished, apply_icon, artwork=True)
                pending_icons.add(task)

            def done(items):
                if not current():
                    return
                clear(results)
                visible_rows.clear()
                if not items:
                    results.addWidget(Empty(tr('尚未添加内容'),tr('为当前实例下载适配的模组、资源包或光影。'),'package',tr('搜索安装'),lambda:self.open_content_download(content_kind)))
                    return
                render_batch(items, 0)

            def render_batch(items, start):
                if not current():
                    return
                icons = []
                end = min(len(items), start + 12)
                for info, size_text in items[start:end]:
                    version=getattr(info,'version','');title=info.name+('  ·  '+version if version else '')
                    detail=getattr(info,'description','') or info.path.name
                    state=[info]
                    item=ContentRow(title,detail,{'mods':'package','resourcepacks':'grid','shaderpacks':'world'}[key],info.enabled if key=='mods' else None)
                    item.text.setToolTip(title+'\n'+info.path.name+'\n'+size_text)
                    if item.check:item.check.clicked.connect(lambda checked=False,s=state,r=item:self.toggle_mod(s,vid,r))
                    icons.append((item, info.path))
                    item.action(tr('打开所在目录'),lambda s=state:self.open_folder(s[0].path.parent),'folder')
                    item.action(tr('移入恢复中心'),lambda s=state:self.remove_content(s[0].path,vid,refresh),'trash','danger')
                    results.addWidget(item);visible_rows.append((item,(title+' '+detail+' '+getattr(info,'mod_id','')+' '+info.path.name).casefold(),state))
                    item.setVisible(query.text().strip().casefold() in visible_rows[-1][1])
                load_icons(icons)
                if end < len(items):
                    QTimer.singleShot(1, holder, lambda: render_batch(items, end))
                elif content_kind == 'mods':
                    batch_control.setEnabled(True)
            def failed(error):
                if current():
                    clear(results);results.addWidget(Empty(tr('操作未完成'),str(error),'package',tr('重试'),refresh))
            scan_job=submitted=self.tasks.submit(scan,done,failed)
        tabs.insertWidget(0,button(tr('刷新'),refresh,glyph='history'));kind.currentIndexChanged.connect(refresh);refresh()

    def toggle_mod(self,state,vid,item):
        from ..mods import set_mod_enabled
        from shiboken6 import isValid
        info=state[0]
        def restore():
            if isValid(item):item.check.setChecked(state[0].enabled);item.check.setEnabled(True)
        if self.mutating:
            restore();self.status.setText(tr('已有文件操作进行中，请稍候'));return
        self.mutating=True;item.check.setEnabled(False)
        def work(job):self.repo.assert_idle(vid);self.repo.assert_writable(info.path);return set_mod_enabled(info,not info.enabled)
        def done(updated):
            self.mutating=False;state[0]=updated
            if isValid(item):
                item.text.detail=item.text.detail.replace(info.path.name,updated.path.name);item.text.setToolTip(item.text.title+'\n'+item.text.detail);item.text.update();restore()
            self.status.setText((tr('已启用 · ') if updated.enabled else tr('已禁用 · '))+updated.name)
        def failed(error):
            self.mutating=False;restore();self.status.setText(tr('模组状态更新失败：')+str(error))
        self.tasks.submit(work,done,failed)

    def remove_content(self,path,vid,refresh):
        if QMessageBox.question(self,tr('移除内容'),tr('将 ')+path.name+tr(' 移入恢复中心？'))!=QMessageBox.StandardButton.Yes:return
        from ..safety import recycle
        def work(job):self.repo.assert_idle(vid);self.repo.assert_writable(path);return recycle(path,path.parent)
        self.task(tr('移除内容'),work,lambda _:refresh())

    def build_worlds(self):
        body=self.page('worlds');seq=self.page_seq['worlds'];vid=self.selected_version
        if not vid:body.addWidget(Empty(tr('先选择一个游戏实例'),tr('选择实例后查看它的世界存档。'),'world',tr('选择实例'),lambda:self.navigate('versions')));return
        repo=self.repo;saves=repo.saves_dir(vid)
        actions=row()
        folder=button(tr('存档文件夹'),lambda:self.open_folder(saves),glyph='folder');folder.setEnabled(saves.is_dir());folder.setToolTip(str(saves));actions.addWidget(folder)
        actions.addStretch();actions.addWidget(button(tr('恢复备份'),self.restore_world,'soft'));body.addLayout(actions)
        holder=QWidget();results=column(holder);body.addWidget(holder);results.addWidget(label(tr('正在读取世界存档…'),'muted'))
        from ..worlds import list_worlds
        def done(worlds):
            if self.page_seq.get('worlds')!=seq:return
            clear(results)
            if not worlds:results.addWidget(Empty(tr('世界等待你来创造'),tr('创建世界后会显示在这里，也可以从 ZIP 备份恢复。'),'world',tr('恢复备份'),self.restore_world));return
            for world in worlds:
                card=Card(world.name,f'{world.version}  ·  {world.game_mode}  ·  {world.last_played_text()}');line=row();line.addStretch()
                line.addWidget(button(tr('打开目录'),lambda w=world:self.open_folder(w.dir),glyph='folder'));line.addWidget(button(tr('备份'),lambda w=world:self.backup_world(w,vid),'soft'))
                line.addWidget(menu_button(lambda w=world:[(tr('数据包管理'),lambda:self.manage_datapacks(w,vid)),(tr('导出世界'),lambda:self.export_world(w,vid))]))
                line.addWidget(button(tr('移除'),lambda w=world:self.remove_content(w.dir,vid,lambda:self.navigate('worlds',force=True)),'danger'));card.body.addLayout(line);results.addWidget(card)
        self.tasks.submit(lambda job:list_worlds(saves),done,self.error)

    def backup_world(self,world,vid):
        from ..worlds import backup_world
        def work(job):self.repo.assert_idle(vid);return backup_world(world,self.repo.game_dir/'backups/worlds')
        self.task(tr('备份世界'),work,lambda path:self.status.setText(tr('已备份 · ')+str(path)))

    def manage_datapacks(self,world,vid):
        from .datapacks import WorldDataPacks
        self.show_subpage(WorldDataPacks(self,vid,world))

    def export_world(self,world,vid):
        path,_=QFileDialog.getSaveFileName(self,tr('导出世界'),world.folder+'.zip',tr('ZIP 存档 (*.zip)'))
        if not path:return
        from ..worlds import export_world
        repo=self.repo
        def work(job):repo.assert_idle(vid);return export_world(world,Path(path),job.cancel)
        self.task(tr('导出世界'),work,lambda result:self.status.setText(tr('已导出 · ')+str(result)),task_repo=repo,task_instance=vid)

    def restore_world(self):
        vid=self.selected_version
        if not vid:return
        path,_=QFileDialog.getOpenFileName(self,tr('恢复世界备份'),'',tr('ZIP 备份 (*.zip)'))
        if not path:return
        from ..saves import restore
        def work(job):self.repo.assert_idle(vid);return restore(Path(path),self.repo.saves_dir(vid),cancel_event=job.cancel)
        self.task(tr('恢复世界备份'),work,lambda _:self.navigate('worlds',force=True))

    def build_logs(self):
        body=self.page('logs');bar=row();bar.addWidget(button(tr('打开实例日志'),lambda:self.open_folder(self.repo.logs_dir(self.selected_version)) if self.selected_version else None,glyph='folder'))
        bar.addWidget(button(tr('崩溃诊断'),self.diagnose));bar.addWidget(button(tr('环境体检'),lambda:self.preflight(self.selected_version)));bar.addStretch();bar.addWidget(button(tr('停止游戏'),lambda:self.process.stop() if self.process and self.process.proc.poll() is None else None,'danger'));body.addLayout(bar)
        body.addWidget(self.logs,1)
        self.logs.setMinimumHeight(450)

    def diagnose(self):
        if not self.selected_version:return
        from .health_report import HealthReport
        self.show_subpage(HealthReport(self,self.selected_version,crash=True))

    def build_settings(self):
        from .settings import SettingsEditor
        body=self.page('settings');self.settings_editor=SettingsEditor(self,external_nav=True)
        self.settings_editor.setMinimumHeight(570);body.addWidget(self.settings_editor,1)

    def manage_java(self,on_selected=None):
        self.navigate('settings')
        self.settings_editor.java_manager.on_selected=on_selected
        self.open_settings_tab(self.settings_editor.tab_names[tr('Java 管理')])
