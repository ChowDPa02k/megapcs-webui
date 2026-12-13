<template>
  <div class="settings-container" :class="{ 'is-mobile': isMobile }">
    <Teleport v-if="settingsNavHost" :to="settingsNavHost">
      <nav class="settings-nav" aria-label="设置目录" ref="navRef">
        <button v-for="item in navItems" :key="item.id" type="button"
                :aria-current="activeSection === item.id ? 'location' : undefined"
                :aria-controls="item.id" @click="scrollToSection(item.id)">
          <el-icon><component :is="item.icon" /></el-icon>
          {{ item.label }}
        </button>
      </nav>
    </Teleport>

    <Teleport :to="settingsActionsHost || 'body'" :disabled="!settingsActionsHost">
      <PageToolbar class="settings-actions">
        <el-button type="primary" :circle="isMobile" aria-label="保存设置" @click="handleSave" :loading="saving">
          <el-icon><Check /></el-icon><span v-if="!isMobile">保存设置</span>
        </el-button>
        <el-button :circle="isMobile" aria-label="恢复推荐配置" @click="handleReset" :loading="resetting">
          <el-icon><RefreshLeft /></el-icon><span v-if="!isMobile">恢复推荐配置</span>
        </el-button>
        <el-select v-if="isMobile" :model-value="activeSection" aria-label="设置目录"
                   style="width: 138px" @change="scrollToSection">
          <el-option v-for="item in navItems" :key="item.id" :label="item.label" :value="item.id" />
        </el-select>
      </PageToolbar>
    </Teleport>

    <div class="settings-content" ref="contentRef" @scroll.passive="syncActiveSection">
      <el-skeleton :loading="loading" :rows="8" animated>
        <el-form
            v-if="formData"
            ref="formRef"
            :model="formData"
            :rules="rules"
            label-width="140px"
            label-position="left"
            @submit.prevent
        >
          <!-- 账号管理 -->
          <section id="section-accounts" class="settings-section">
            <h2>账号管理</h2>
            <div class="settings-fields">
              <AccountManagementSection />
            </div>
          </section>

          <!-- 多账号资源配额 -->
          <section id="section-budget" class="settings-section">
            <h2>资源配额</h2>
            <div class="settings-fields">
              <BudgetPanel />
            </div>
          </section>

          <!-- 服务器配置 -->
          <section id="section-server" class="settings-section">
            <h2>服务器配置</h2>
            <div class="settings-fields">
              <el-form-item label="监听地址" prop="server.host">
                <el-input
                    v-model="formData.server.host"
                    placeholder="例如: 127.0.0.1"
                    clearable
                >
                  <template #prepend>
                    <el-icon><Connection /></el-icon>
                  </template>
                </el-input>
                <div class="form-tip">服务器监听的IP地址</div>
              </el-form-item>

              <el-form-item label="监听端口" prop="server.port">
                <el-input-number
                    v-model="formData.server.port"
                    :min="1"
                    :max="65535"
                    :step="1"
                />
                <div class="form-tip">服务器监听的端口号，修改后需要重启服务器</div>
              </el-form-item>
            </div>
          </section>

          <!-- 界面偏好 -->
          <section id="section-ui" class="settings-section">
            <h2>界面偏好</h2>
            <div class="settings-fields">
              <el-form-item label="保留网盘目录">
                <el-switch v-model="formData.ui!.remember_netdisk_path" />
                <div class="form-tip">
                  开启后，从其他页面切回「网盘管理」时回到上次浏览的目录（按账号分别记忆，刷新页面后回到根目录）；
                  关闭则每次回到根目录
                </div>
              </el-form-item>

              <el-form-item label="账号快捷切换条">
                <el-switch v-model="formData.ui!.account_quick_bar" />
                <div class="form-tip">
                  开启后，登录多个账号时在顶部栏横向列出所有账号，点击即可切换（原头像下拉菜单保留；手机端不显示）
                </div>
              </el-form-item>

              <el-form-item label="高亮失效分享">
                <el-switch v-model="formData.ui!.highlight_dead_shares" />
                <div class="form-tip">
                  在「我的分享」里用浅红底标出文件已被删除的分享、浅黄底标出已过期的分享
                </div>
              </el-form-item>

              <el-form-item label="失效分享只能取消">
                <el-switch v-model="formData.ui!.disable_dead_share_actions" />
                <div class="form-tip">
                  开启后，失效分享的「提取码」「复制」「有效期」按钮置灰，只保留「取消分享」
                </div>
              </el-form-item>
            </div>
          </section>

          <!-- Web 访问认证设置 -->
          <section id="section-auth" class="settings-section">
            <h2>访问认证</h2>
            <div class="settings-fields">
              <AuthSettingsSection />
            </div>
          </section>

          <!-- 下载配置 -->
          <section id="section-download" class="settings-section">
            <header>
              <h2>下载配置</h2>
              <SettingsNotice>请在「资源配额」中为每个账号设置下载线程数和最大并发任务数。</SettingsNotice>
            </header>
            <div class="settings-fields">
              <dl v-if="recommended" class="membership-summary">
                <div><dt>会员等级</dt><dd>{{ recommended.vip_name }}</dd></div>
                <div><dt>推荐线程数</dt><dd>{{ recommended.recommended.threads }} 个</dd></div>
                <div><dt>推荐分片大小</dt><dd>{{ recommended.recommended.chunk_size }} MB</dd></div>
                <div><dt>最大同时下载</dt><dd>{{ recommended.recommended.max_tasks }} 个文件</dd></div>
              </dl>

              <!-- 警告提示 -->
              <SettingsNotice
                  v-if="recommended && recommended.warnings && recommended.warnings.length > 0"
                  type="warning"
                  style="margin-bottom: 20px"
              >
                <template #default>
                  <div v-for="(warning, index) in recommended.warnings" :key="index">
                    <div style="white-space: pre-wrap">{{ warning }}</div>
                  </div>
                </template>
              </SettingsNotice>

              <el-form-item label="下载目录" prop="download.download_dir">
                <div class="input-with-button">
                  <el-input
                      v-model="formData.download.download_dir"
                      placeholder="请输入绝对路径，例如: /app/downloads 或 D:\Downloads"
                      clearable
                  >
                    <template #prepend>
                      <el-icon><Folder /></el-icon>
                    </template>
                  </el-input>
                  <el-button
                      type="primary"
                      aria-label="浏览下载目录"
                      @click="handleSelectDownloadDir"
                  >
                    <el-icon><FolderOpened /></el-icon>
                    <span v-if="!isMobile">浏览</span>
                  </el-button>
                </div>
                <div class="form-tip">
                  <div>文件下载的保存目录，必须使用绝对路径</div>
                  <div style="margin-top: 4px;">
                    Windows 示例: <code>D:\Downloads</code> 或 <code>C:\Users\YourName\Downloads</code><br/>
                    Linux/Docker 示例: <code>/app/downloads</code> 或 <code>/home/user/downloads</code>
                  </div>
                </div>
              </el-form-item>

              <el-form-item label="下载时选择目录" prop="download.ask_each_time">
                <el-switch
                    v-model="formData.download.ask_each_time"
                    active-text="每次询问"
                    inactive-text="使用默认"
                />
                <div class="form-tip">
                  开启后，每次下载都会弹出文件资源管理器让您选择保存位置；
                  关闭后将直接使用默认下载目录
                </div>
              </el-form-item>


              <!-- 分片大小说明（自适应，不可配置） -->
              <SettingsNotice
                  title="智能分片大小"
                  type="info"
                  style="margin-bottom: 16px"
              >
                <template #default>
                  <div>
                    系统会根据文件大小和您的VIP等级自动选择最优分片大小：<br/>
                    • 小文件（&lt;5MB）使用 256KB 分片<br/>
                    • 中等文件（5-10MB）使用 512KB 分片<br/>
                    • 中大型文件（10-500MB）使用 1MB-4MB 分片<br/>
                    • 大文件（≥500MB）使用 5MB 分片<br/>
                    • VIP限制：普通用户最高4MB，普通会员最高4MB，SVIP最高5MB<br/>
                    • 注意：百度网盘限制单个Range请求最大5MB，超过会返回403错误
                  </div>
                </template>
              </SettingsNotice>

              <el-form-item label="最大重试次数" prop="download.max_retries">
                <el-input-number
                    v-model="formData.download.max_retries"
                    :min="0"
                    :max="10"
                    :step="1"
                />
                <div class="form-tip">下载分片失败后的重试次数，0 表示不重试</div>
              </el-form-item>
            </div>
          </section>

          <!-- 上传配置 -->
          <section id="section-upload" class="settings-section">
            <header>
              <h2>上传配置</h2>
              <SettingsNotice>请在「资源配额」中为每个账号设置上传线程数和最大并发任务数。</SettingsNotice>
            </header>
            <div class="settings-fields">

              <el-form-item label="最大重试次数" prop="upload.max_retries">
                <el-input-number
                    v-model="formData.upload.max_retries"
                    :min="0"
                    :max="10"
                    :step="1"
                />
                <div class="form-tip">上传分片失败后的重试次数，0 表示不重试</div>
              </el-form-item>

              <el-form-item label="跳过隐藏文件" prop="upload.skip_hidden_files">
                <el-switch
                    v-model="formData.upload.skip_hidden_files"
                    active-text="跳过"
                    inactive-text="不跳过"
                />
                <div class="form-tip">
                  上传文件夹时是否跳过以"."开头的隐藏文件/文件夹（如 .git、.DS_Store 等）
                </div>
              </el-form-item>

              <el-form-item label="跳过秒传" prop="upload.skip_rapid_upload">
                <el-switch
                    v-model="formData.upload.skip_rapid_upload"
                    active-text="默认跳过"
                    inactive-text="先尝试秒传"
                />
                <div class="form-tip">
                  同 BaiduPCS-Go v4.0.0 的 <code>--norapid</code>：开启后上传不再整文件计算 MD5、不尝试秒传，直接分片上传（合并时使用服务器返回的分片校验值）。
                  适合上传网盘里肯定没有的新文件（如自己打包的压缩包），可省去读取整个文件的时间；但相同文件也会重新完整上传。
                  上传对话框中可对单次上传单独开关；自动备份等未单独指定的上传跟随此设置，修改后对之后开始的任务生效。
                </div>
              </el-form-item>

              <!-- 分片大小说明（自适应，不可配置） -->
              <SettingsNotice
                  title="智能分片大小（自动适配）"
                  type="info"
              >
                <template #default>
                  <div>
                    系统会根据文件大小和您的VIP等级自动选择最优分片大小：<br/>
                    • 普通用户：固定 4MB 分片<br/>
                    • 普通会员：智能选择 4-16MB 分片<br/>
                    • 超级会员：智能选择 4-32MB 分片<br/>
                    <br/>
                    <strong>重要说明：</strong><br/>
                    • 上传时的实际分片大小（4-32MB）用于提升传输效率<br/>
                  </div>
                </template>
              </SettingsNotice>
            </div>
          </section>

          <!-- 冲突策略配置 -->
          <section id="section-conflict" class="settings-section">
            <header>
              <h2>冲突策略配置</h2>
              <SettingsNotice>上传或下载时，如果目标路径已有同名文件，系统会按默认策略处理。你也可以在每次操作时单独选择。</SettingsNotice>
            </header>
            <div class="settings-fields">
              <el-form-item label="上传默认策略">
                <el-select
                    v-model="formData!.conflict_strategy!.default_upload_strategy"
                    placeholder="请选择上传冲突策略"
                    style="width: 100%"
                >
                  <el-option value="smart_dedup" label="智能去重">
                    <div class="strategy-option">
                      <span>智能去重</span>
                      <el-tooltip content="比较文件内容，相同则秒传，不同则自动重命名" placement="right">
                        <el-icon class="info-icon"><InfoFilled /></el-icon>
                      </el-tooltip>
                    </div>
                  </el-option>
                  <el-option value="auto_rename" label="自动重命名">
                    <div class="strategy-option">
                      <span>自动重命名</span>
                      <el-tooltip content="如果远程路径已存在文件则自动生成新文件名" placement="right">
                        <el-icon class="info-icon"><InfoFilled /></el-icon>
                      </el-tooltip>
                    </div>
                  </el-option>
                  <el-option value="overwrite" label="覆盖">
                    <div class="strategy-option">
                      <span>覆盖</span>
                      <el-tooltip content="直接覆盖远程已存在的文件（危险操作）" placement="right">
                        <el-icon class="info-icon"><InfoFilled /></el-icon>
                      </el-tooltip>
                    </div>
                  </el-option>
                </el-select>
                <div class="form-tip">
                  上传文件时的默认冲突处理策略（推荐：智能去重）
                </div>
              </el-form-item>

              <el-form-item label="下载默认策略">
                <el-select
                    v-model="formData!.conflict_strategy!.default_download_strategy"
                    placeholder="请选择下载冲突策略"
                    style="width: 100%"
                >
                  <el-option value="overwrite" label="覆盖">
                    <div class="strategy-option">
                      <span>覆盖</span>
                      <el-tooltip content="如果本地文件已存在则覆盖" placement="right">
                        <el-icon class="info-icon"><InfoFilled /></el-icon>
                      </el-tooltip>
                    </div>
                  </el-option>
                  <el-option value="skip" label="跳过">
                    <div class="strategy-option">
                      <span>跳过</span>
                      <el-tooltip content="如果本地文件已存在则跳过下载" placement="right">
                        <el-icon class="info-icon"><InfoFilled /></el-icon>
                      </el-tooltip>
                    </div>
                  </el-option>
                  <el-option value="auto_rename" label="自动重命名">
                    <div class="strategy-option">
                      <span>自动重命名</span>
                      <el-tooltip content="如果本地文件已存在则自动生成新文件名" placement="right">
                        <el-icon class="info-icon"><InfoFilled /></el-icon>
                      </el-tooltip>
                    </div>
                  </el-option>
                </el-select>
                <div class="form-tip">
                  下载文件时的默认冲突处理策略（推荐：覆盖）
                </div>
              </el-form-item>
            </div>
          </section>

          <!-- 转存配置 -->
          <section id="section-transfer" class="settings-section">
            <h2>转存配置</h2>
            <div class="settings-fields">
              <el-form-item label="默认行为">
                <el-radio-group v-model="transferBehavior">
                  <el-radio value="transfer_only">仅转存到网盘</el-radio>
                  <el-radio value="transfer_and_download">转存后自动下载</el-radio>
                </el-radio-group>
                <div class="form-tip">
                  选择"转存后自动下载"时，会根据下载配置决定是否弹出文件选择器
                </div>
              </el-form-item>

              <el-form-item label="网盘临时目录">
                <el-button :loading="cleaningTempDirs" @click="openTempCleanupDialog">
                  清理残留临时目录
                </el-button>
                <div class="form-tip">
                  分享直下 / 分享同步（仅同步到本地）会先把文件转存到网盘临时目录再下载，任务中断时可能留下残留、占用网盘空间。
                  只清理当前账号网盘中没有任务在用的目录。
                </div>
              </el-form-item>
            </div>
          </section>

          <!-- 分享同步 -->
          <section id="section-sharesync" class="settings-section">
            <h2>分享同步</h2>
            <div class="settings-fields">
              <el-form-item label="排除规则常用词表">
                <div class="preset-rules-editor">
                  <div class="preset-rules-kind-row">
                    <el-radio-group v-model="presetKind" size="small" aria-label="常用规则类型">
                      <el-radio-button value="glob">通配符</el-radio-button>
                      <el-radio-button value="regex" :disabled="!regexRuleSupported">正则表达式</el-radio-button>
                    </el-radio-group>
                    <span
                        v-if="!regexRuleSupported && regexRuleReady"
                        class="preset-rules-empty"
                    >当前后端仅支持通配符</span>
                  </div>
                  <div class="preset-rules-tags">
                    <el-tag
                        v-for="(p, i) in activePresetRules"
                        :key="presetKind + p + i"
                        closable
                        :type="presetKind === 'regex' ? 'warning' : 'info'"
                        style="margin: 2px 4px 2px 0"
                        @close="removePresetRule(i)"
                    ><span v-if="presetKind === 'regex'" class="rule-kind">正则</span>{{ p }}</el-tag>
                    <span
                        v-if="activePresetRules.length === 0"
                        class="preset-rules-empty"
                    >暂无常用规则</span>
                  </div>
                  <div class="preset-rules-input-row">
                    <!-- textarea：回车提交；粘贴多行 → 每行一条（与订阅编辑器一致）。
                         逗号等标点是合法文件名字符，不作分隔。 -->
                    <el-input
                        v-model="presetRuleInput"
                        type="textarea"
                        :autosize="{ minRows: 1, maxRows: 4 }"
                        resize="none"
                        :placeholder="presetKind === 'regex' ? '输入正则，每行一条' : '输入规则，每行一条'"
                        :aria-label="presetKind === 'regex' ? '输入正则常用规则' : '输入通配符常用规则'"
                        @keydown.enter="onPresetRuleEnter"
                    />
                    <el-button type="primary" :loading="validatingPresets" @click="addPresetRules">添加</el-button>
                    <el-button text @click="showPresetRuleHelp = !showPresetRuleHelp">
                      <el-icon style="margin-right: 2px"><QuestionFilled /></el-icon>使用说明
                    </el-button>
                  </div>
                  <p v-if="presetRuleError" class="preset-rules-error" role="alert">{{ presetRuleError }}</p>
                </div>
                <div class="form-tip">
                  创建/编辑分享同步订阅时，词表中的规则可一键点选添加，免去重复手输。
                </div>
                <ExcludeRuleHelp v-if="showPresetRuleHelp" :kind="presetKind" />
              </el-form-item>
            </div>
          </section>

          <!-- 加密设置 -->
          <section id="section-encryption" class="settings-section">
            <h2>加密设置</h2>
            <div class="settings-fields">
              <!-- 免责声明 -->
              <SettingsNotice
                  type="error"
                  style="margin-bottom: 16px"
              >
                <template #title>
                  <strong>重要提示</strong>
                  <div>
                    本加密功能采用客户端侧加密技术，可在一定程度上保护您的文件隐私，但请注意：
                    <ul style="margin: 8px 0 0 0; padding-left: 20px; line-height: 1.8;">
                      <li>加密技术无法提供100%的绝对安全保障，百度官方可能通过其他技术手段检测到加密文件</li>
                      <li>强烈建议对重要文件进行多重备份，并妥善保管加密密钥</li>
                      <li>使用前请充分了解相关风险，并自行评估是否适合您的使用场景</li>
                    </ul>
                  </div>
                </template>
              </SettingsNotice>

              <!-- 加密状态卡片 -->
              <div class="encryption-status">
                <div class="status-header">
                  <span class="status-label">加密密钥状态</span>
                  <el-tag :type="encryptionStatus?.has_key ? 'success' : 'info'" size="small">
                    {{ encryptionStatus?.has_key ? '已配置' : '未配置' }}
                  </el-tag>
                </div>
                <div v-if="encryptionStatus?.has_key" class="status-detail">
                  算法: {{ encryptionStatus.algorithm }}<br>
                  创建时间: {{ encryptionStatus.key_created_at ? formatDate(encryptionStatus.key_created_at) : '-' }}
                </div>
              </div>

              <!-- 未配置密钥时显示 -->
              <div v-if="!encryptionStatus?.has_key" class="encryption-form">
                <el-form-item label="加密算法" class="with-action">
                  <el-select v-model="keyAlgorithm" style="width: 100%">
                    <el-option value="AES-256-GCM" label="AES-256-GCM（推荐）" />
                    <el-option value="ChaCha20-Poly1305" label="ChaCha20-Poly1305" />
                  </el-select>
                  <el-button type="primary" @click="handleGenerateKey">
                    <el-icon><Key /></el-icon>
                    生成新密钥
                  </el-button>
                </el-form-item>
                <el-form-item label="已有密钥" class="with-action">
                  <el-input v-model="encryptionKey" placeholder="粘贴Base64编码的密钥" />
                  <el-button @click="handleImportKey">
                    <el-icon><Upload /></el-icon>
                    导入密钥
                  </el-button>
                </el-form-item>
              </div>

              <!-- 已配置密钥时显示 -->
              <div v-else class="settings-button-row">
                <el-button @click="handleExportKey">
                  <el-icon><CopyDocument /></el-icon>
                  导出密钥
                </el-button>
                <el-button type="danger" plain @click="handleDeleteKey">
                  <el-icon><Delete /></el-icon>
                  删除密钥
                </el-button>
              </div>

              <!-- 导出解密数据区域 -->
              <el-divider v-if="encryptionStatus?.has_key" content-position="left">导出解密数据</el-divider>
              <div v-if="encryptionStatus?.has_key" class="export-decrypt-section">
                <SettingsNotice
                    type="warning"
                    style="margin-bottom: 16px"
                >
                  <template #title>
                    <strong>安全提示：</strong>导出的数据包含敏感的加密密钥和文件映射信息，请妥善保管！
                  </template>
                </SettingsNotice>

                <div class="settings-button-row">
                  <el-button type="primary" @click="handleExportDecryptBundle" :loading="exportingBundle">
                    <el-icon><Download /></el-icon>
                    导出解密数据包
                  </el-button>
                  <el-dropdown @command="handleSeparateExport" trigger="click">
                    <el-button :loading="exportingSeparate">
                      <el-icon><Document /></el-icon>
                      分别导出
                      <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                    </el-button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item command="keys">导出密钥配置 (encryption.json)</el-dropdown-item>
                        <el-dropdown-item command="mapping">导出映射数据 (mapping.json)</el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                </div>

                <div class="form-tip" style="margin-top: 12px">
                  <strong>解密数据包</strong>：包含 encryption.json（密钥配置）和 mapping.json（文件映射），可配合 decrypt-cli 工具在其他机器上解密文件。
                </div>
              </div>

              <SettingsNotice type="warning" style="margin-top: 16px">
                <template #title>
                  <strong>重要提示：</strong>请妥善保管加密密钥。如果密钥丢失，将无法解密已加密的文件！
                </template>
              </SettingsNotice>

              <div class="form-tip" style="margin-top: 12px">
                加密密钥用于自动备份和上传时的客户端侧加密。配置密钥后，可在创建备份任务或上传文件时选择是否启用加密。
              </div>
            </div>
          </section>

          <!-- 自动备份设置 -->
          <section id="section-backup" class="settings-section">
            <header>
              <h2>上传备份触发方式</h2>
              <p>监听本地文件变化，配合定期扫描，避免遗漏需要备份的文件。</p>
              <SettingsNotice v-if="!encryptionStatus?.has_key" type="warning">
                请先配置加密密钥，再启用自动备份。
              </SettingsNotice>
            </header>
            <div class="settings-fields backup-fields">
              <!-- 文件监听能力状态 -->
              <div class="watch-capability">
                <div class="capability-header">
                  <span class="capability-label">文件监听能力</span>
                  <el-tag :type="watchCapability?.available ? 'success' : 'danger'" size="small">
                    {{ watchCapability?.available ? '可用' : '不可用' }}
                  </el-tag>
                </div>
                <div class="capability-detail">
                  平台: {{ watchCapability?.platform || '-' }} | 后端: {{ watchCapability?.backend || '-' }}
                </div>
                <div v-if="watchCapability?.reason" class="capability-reason">
                  原因: {{ watchCapability.reason }}
                </div>
                <div v-if="watchCapability?.suggestion" class="capability-suggestion">
                  建议: {{ watchCapability.suggestion }}
                </div>
                <SettingsNotice v-if="watchCapability?.warnings?.length" type="warning" style="margin-top: 8px">
                  <div v-for="(warning, index) in watchCapability.warnings" :key="index">
                    {{ warning }}
                  </div>
                </SettingsNotice>
              </div>

              <el-form-item label="文件系统监听">
                <el-switch
                    v-model="triggerConfig.upload_trigger.watch_enabled"
                    :disabled="!encryptionStatus?.has_key || !watchCapability?.available"
                    @change="handleTriggerConfigChange"
                />
                <div class="form-tip">实时检测本地文件变化。</div>
              </el-form-item>

              <template v-if="triggerConfig.upload_trigger.watch_enabled">
                <el-form-item label="定期增量扫描">
                  <el-switch
                      v-model="triggerConfig.upload_trigger.fallback_interval_enabled"
                      :disabled="!encryptionStatus?.has_key"
                      @change="handleTriggerConfigChange"
                  />
                  <div class="form-tip">按间隔检查新增或修改的文件，最短间隔为 10 分钟。</div>
                </el-form-item>
                <el-form-item v-if="triggerConfig.upload_trigger.fallback_interval_enabled" class="scan-option" label="扫描间隔（分钟）">
                  <el-input-number
                      v-model="triggerConfig.upload_trigger.fallback_interval_minutes"
                      :min="10"
                      :max="1440"
                      :step="10"
                      :disabled="!encryptionStatus?.has_key"
                      @change="handleTriggerConfigChange"
                  />
                </el-form-item>

                <el-form-item label="每日全量扫描">
                  <el-switch
                      v-model="triggerConfig.upload_trigger.fallback_scheduled_enabled"
                      :disabled="!encryptionStatus?.has_key"
                      @change="handleTriggerConfigChange"
                  />
                  <div class="form-tip">每天在指定时间扫描整个备份目录。</div>
                </el-form-item>
                <el-form-item v-if="triggerConfig.upload_trigger.fallback_scheduled_enabled" class="scan-option" label="扫描时间">
                  <el-time-picker
                      v-model="uploadScheduledTime"
                      format="HH:mm"
                      :disabled="!encryptionStatus?.has_key"
                      @change="handleUploadScheduledTimeChange"
                  />
                </el-form-item>
              </template>
            </div>

            <hr class="backup-divider" />
            <header>
              <h2>下载备份触发方式</h2>
              <p>网盘不提供目录变化通知，下载备份只能通过轮询检查云端文件。</p>
            </header>
            <div class="settings-fields">
              <el-form-item label="轮询模式">
                <el-radio-group
                    v-model="triggerConfig.download_trigger.poll_mode"
                    :disabled="!encryptionStatus?.has_key"
                    @change="handleTriggerConfigChange"
                >
                  <el-radio value="interval">间隔轮询</el-radio>
                  <el-radio value="scheduled">指定时间（推荐）</el-radio>
                </el-radio-group>
              </el-form-item>

              <el-form-item v-if="triggerConfig.download_trigger.poll_mode === 'interval'" label="轮询间隔（分钟）">
                <el-input-number
                    v-model="triggerConfig.download_trigger.poll_interval_minutes"
                    :min="10"
                    :max="1440"
                    :step="10"
                    :disabled="!encryptionStatus?.has_key"
                    @change="handleTriggerConfigChange"
                />
                <div class="form-tip">每隔指定时间检查云端文件变化（最小 10 分钟，防止触发风控）</div>
              </el-form-item>

              <el-form-item v-if="triggerConfig.download_trigger.poll_mode === 'scheduled'" label="轮询时间">
                <el-time-picker
                    v-model="downloadScheduledTime"
                    format="HH:mm"
                    :disabled="!encryptionStatus?.has_key"
                    @change="handleDownloadScheduledTimeChange"
                />
                <div class="form-tip">每天在指定时间检查云端文件变化（推荐凌晨，避免频繁API调用）</div>
              </el-form-item>

              <SettingsNotice>建议选择「指定时间」，避免频繁调用接口导致限速。</SettingsNotice>
            </div>

            <hr class="backup-divider" />
            <h2>双向同步触发方式</h2>
            <div class="settings-fields">
              <SettingsNotice type="info">
                <template #title>同步备份复用上传备份的触发设置</template>
                <template #default>
                  <div>
                    双向同步配置会自动使用上方「上传备份触发方式」中的文件监听和轮询兜底设置来检测本地变化，同时按相同的间隔/时间轮询云端目录以发现远端变更。无需额外配置。
                  </div>
                </template>
              </SettingsNotice>
            </div>
          </section>

          <!-- 网络代理配置 -->
          <section id="section-proxy" class="settings-section">
            <h2>网络代理</h2>
            <div class="settings-fields">
              <el-form-item label="代理类型">
                <el-radio-group v-model="proxyType" @change="handleProxyTypeChange">
                  <el-radio value="none">无代理</el-radio>
                  <el-radio value="http">HTTP 代理</el-radio>
                  <el-radio value="socks5">SOCKS5 代理</el-radio>
                </el-radio-group>
              </el-form-item>

              <template v-if="proxyType !== 'none'">
                <el-form-item label="主机地址">
                  <el-input
                      v-model="proxyHost"
                      placeholder="例如: 127.0.0.1"
                      clearable
                  />
                </el-form-item>

                <el-form-item label="端口">
                  <el-input-number
                      v-model="proxyPort"
                      :min="1"
                      :max="65535"
                      :step="1"
                  />
                </el-form-item>

                <el-form-item label="用户名">
                  <el-input
                      v-model="proxyUsername"
                      placeholder="可选"
                      clearable
                  />
                </el-form-item>

                <el-form-item label="密码">
                  <el-input
                      v-model="proxyPassword"
                      type="password"
                      placeholder="可选"
                      show-password
                      clearable
                      autocomplete="new-password"
                  />
                </el-form-item>

                <el-form-item label="自动回退">
                  <el-switch
                      v-model="proxyAllowFallback"
                      active-text="允许"
                      inactive-text="禁止"
                  />
                  <div class="form-tip" style="margin-top: 4px;">
                    代理故障时自动回退到直连模式。关闭后，若代理不可用将无法访问本页面，需手动编辑 config/app.toml 修改代理配置。
                  </div>
                </el-form-item>

                <!-- 代理运行状态指示器 -->
                <el-form-item label="运行状态">
                  <div class="proxy-status-indicator">
                    <el-tag
                        v-if="proxyRuntimeStatus === 'normal'"
                        type="success"
                        effect="light"
                        size="small"
                    >
                      ● 代理正常
                    </el-tag>
                    <el-tag
                        v-else-if="proxyRuntimeStatus === 'fallen_back_to_direct'"
                        type="warning"
                        effect="light"
                        size="small"
                    >
                      ● 已回退到直连
                    </el-tag>
                    <el-tag
                        v-else-if="proxyRuntimeStatus === 'probing'"
                        type="primary"
                        effect="light"
                        size="small"
                        class="probing-tag"
                    >
                      ● 探测中
                      <span v-if="proxyNextProbeIn !== null"> ({{ proxyNextProbeIn }}s)</span>
                    </el-tag>
                    <el-tag
                        v-else
                        type="info"
                        effect="light"
                        size="small"
                    >
                      ● 未配置
                    </el-tag>
                    <span v-if="proxyFlapCount > 0" class="flap-count">
                  抖动次数: {{ proxyFlapCount }}
                </span>
                  </div>
                </el-form-item>

                <!-- 测试连接按钮 -->
                <el-form-item label=" ">
                  <el-button
                      type="primary"
                      plain
                      :loading="testingProxy"
                      @click="handleTestProxy"
                      :disabled="!proxyHost || !proxyPort"
                  >
                    <el-icon v-if="!testingProxy"><Connection /></el-icon>
                    测试连接
                  </el-button>
                </el-form-item>
              </template>

              <div class="form-tip">
                配置代理后，所有网络请求（登录、API 调用、文件下载）将通过代理服务器转发。保存后立即生效，无需重启。
              </div>
            </div>
          </section>

          <!-- 消息通知 -->
          <section id="section-notification" class="settings-section">
            <h2>消息通知</h2>
            <div class="settings-fields">
              <NotificationSettingsSection v-model="formData.notification!" />
            </div>
          </section>

          <section id="section-plugin" class="settings-section">
            <h2>插件</h2>
            <div class="settings-fields"><PluginSection /></div>
          </section>

          <!-- 关于信息 -->
          <section id="section-about" class="settings-section">
            <h2>关于</h2>
            <div class="settings-fields">
              <div class="about-content">
                <div class="about-item">
                  <span class="label">项目名称</span>
                  <span class="value">网盘</span>
                </div>
                <div class="about-item">
                  <span class="label">版本</span>
                  <span class="value">{{ APP_VERSION_LABEL }}</span>
                </div>
                <div class="about-item">
                  <span class="label">后端技术</span>
                  <span class="value">Rust + Axum + Tokio</span>
                </div>
                <div class="about-item">
                  <span class="label">前端技术</span>
                  <span class="value">Vue 3 + TypeScript + Element Plus</span>
                </div>
                <div class="about-item">
                  <span class="label">许可证</span>
                  <span class="value">MIT License</span>
                </div>
                <div class="about-item">
                  <span class="label">项目仓库</span>
                  <a
                      class="value repo-link"
                      href="https://github.com/komorebiCarry/BaiduPCS-Rust"
                      target="_blank"
                      rel="noopener noreferrer"
                  >
                    GitHub
                  </a>
                </div>
              </div>
            </div>
          </section>
        </el-form>
      </el-skeleton>
    </div>

    <!-- 目录选择器 -->
    <FilePickerModal
        v-model="showDirPicker"
        mode="select-directory"
        title="选择下载目录"
        confirm-text="确定"
        :initial-path="formData?.download?.download_dir"
        @confirm="handleDirConfirm"
    />

    <!-- 清理残留临时目录对话框 -->
    <el-dialog
        v-model="tempCleanupDialogVisible"
        title="清理残留临时目录"
        :width="isMobile ? '92%' : '480px'"
        :close-on-click-modal="!cleaningTempDirs"
        :show-close="!cleaningTempDirs"
    >
      <p class="temp-cleanup-desc">
        将删除当前账号网盘临时目录中、已经没有任何转存或下载任务在用的残留目录。删除的文件会进入网盘回收站，清空回收站后才会释放空间。
      </p>
      <el-checkbox v-model="tempCleanupIncludeForeign" :disabled="cleaningTempDirs">
        同时清理其他实例留下的目录
      </el-checkbox>
      <SettingsNotice
          v-if="tempCleanupIncludeForeign"
          type="warning"
          style="margin-top: 12px"
      >
        <template #title>
          同一个百度账号同时登录在多个实例上时，会删掉其他实例正在使用的目录。仅在确认没有其他实例在运行时勾选（例如容器重建前遗留的目录）。
        </template>
      </SettingsNotice>
      <template #footer>
        <el-button :disabled="cleaningTempDirs" @click="tempCleanupDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="cleaningTempDirs" @click="handleCleanupTempDirs">
          开始清理
        </el-button>
      </template>
    </el-dialog>

    <!-- 密钥显示对话框 -->
    <el-dialog v-model="showKeyDialog" title="加密密钥" width="450px" :close-on-click-modal="false">
      <SettingsNotice type="warning" style="margin-bottom: 16px">
        <template #title>请立即备份此密钥到安全的地方！</template>
      </SettingsNotice>
      <el-input
          :model-value="encryptionKey"
          :type="showKey ? 'text' : 'password'"
          readonly
          class="key-input"
      >
        <template #suffix>
          <el-button link @click="showKey = !showKey">
            <el-icon v-if="!showKey"><View /></el-icon>
            <el-icon v-else><Hide /></el-icon>
          </el-button>
          <el-button link @click="copyToClipboard(encryptionKey)">
            <el-icon><CopyDocument /></el-icon>
          </el-button>
        </template>
      </el-input>
      <template #footer>
        <el-button type="primary" @click="showKeyDialog = false; encryptionKey = ''; showKey = false">
          我已保存密钥
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import SettingsNotice from '@/components/settings/SettingsNotice.vue'
import PageToolbar from '@/components/PageToolbar.vue'
import { ref, reactive, computed, onMounted, onUnmounted, nextTick, inject, watch, type Ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { useIsMobile } from '@/utils/responsive'
import { APP_VERSION_LABEL } from '@/utils/version'
import {
  describeRuleErrorFrom,
  mergeRules,
  normalizeRuleList,
  parseRuleInput,
  sameRuleList,
  type ExcludeRuleKind as RuleKind,
} from '@/utils/excludeRules'
import { getExcludeRuleCapabilities, validateExcludeRules } from '@/api/shareSync'
import { useConfigStore } from '@/stores/config'
import type { AppConfig, ProxyType, ProxyRuntimeStatus } from '@/api/config'
import {
  getRecommendedConfig,
  resetToRecommended,
  getProxyStatus,
  testProxyConnection,
  normalizeNotificationConfig,
} from '@/api/config'
import type { UploadConflictStrategy } from '@/api/upload'
import type { DownloadConflictStrategy } from '@/api/download'
import { FilePickerModal } from '@/components/FilePicker'
import AuthSettingsSection from '@/components/settings/AuthSettingsSection.vue'
import AccountManagementSection from '@/components/settings/AccountManagementSection.vue'
import PluginSection from '@/components/settings/PluginSection.vue'
import NotificationSettingsSection from '@/components/settings/NotificationSettingsSection.vue'
import BudgetPanel from '@/views/settings/BudgetPanel.vue'
import ExcludeRuleHelp from '@/components/ExcludeRuleHelp.vue'
import {
  Bell, Lock, Management,
  Check,
  RefreshLeft,
  Monitor,
  Connection,
  Download,
  Upload,
  Folder,
  InfoFilled,
  User,
  Files,
  Share,
  FolderOpened,
  Key,
  CopyDocument,
  Delete,
  View,
  Hide,
  Refresh,
  Document,
  ArrowDown,
  Promotion,
  QuestionFilled,
  Operation,
} from '@element-plus/icons-vue'
import { getTransferConfig, updateTransferConfig } from '@/api/config'
import { cleanupOrphanedTempDirs } from '@/api/transfer'
import {
  getEncryptionStatus,
  generateEncryptionKey,
  importEncryptionKey,
  exportEncryptionKey,
  deleteEncryptionKey,
  getWatchCapability,
  getTriggerConfig,
  updateTriggerConfig,
  exportDecryptBundle,
  downloadMappingJson,
  downloadKeysJson,
  type EncryptionStatus,
  type WatchCapability,
  type GlobalTriggerConfig,
} from '@/api/autobackup'

const configStore = useConfigStore()
const route = useRoute()

// 响应式检测
const isMobile = useIsMobile()

// 状态
const loading = ref(false)
const saving = ref(false)
const resetting = ref(false)
const formRef = ref<FormInstance>()
const formData = ref<AppConfig | null>(null)
const recommended = ref<any>(null)
const transferBehavior = ref('transfer_only')

// ==================== 分享同步：排除规则常用词表 ====================
const presetRuleInput = ref('')
const showPresetRuleHelp = ref(false)
// 词表类型：通配符（历史默认）/ 正则，两类独立存储
const presetKind = ref<RuleKind>('glob')
const regexRuleSupported = ref(false)
const regexRuleReady = ref(false)
const presetRuleError = ref<string | null>(null)
const validatingPresets = ref(false)

const activePresetRules = computed<string[]>(() => {
  const cfg = formData.value?.share_sync
  if (!cfg) return []
  return presetKind.value === 'regex'
      ? normalizeRuleList(cfg.exclude_regex_preset_rules)
      : normalizeRuleList(cfg.exclude_preset_rules)
})

async function loadRuleCapabilities() {
  try {
    const caps = await getExcludeRuleCapabilities()
    regexRuleSupported.value = caps.supports_regex === true
  } catch {
    regexRuleSupported.value = false
  } finally {
    regexRuleReady.value = true
  }
}

/**
 * 提交输入框内容：按行拆成规则并写入当前类型的词表（正则先经后端校验）。
 *
 * 校验是异步的：发起时快照类型、输入与两份词表，返回后任何一项已变（用户继续
 * 输入、切换类型、删除/重载词表）就整批丢弃，既不覆盖更新的文本，也不会把
 * 已删掉的词表项复活。只有来源输入仍未变时才清空它。
 */
async function addPresetRules() {
  const cfg = formData.value?.share_sync
  if (!cfg) return
  const inputSnapshot = presetRuleInput.value
  const incoming = parseRuleInput(inputSnapshot)
  if (incoming.length === 0 || validatingPresets.value) return
  const kind = presetKind.value
  const globs = normalizeRuleList(cfg.exclude_preset_rules)
  const regexes = normalizeRuleList(cfg.exclude_regex_preset_rules)
  const nextGlobs = kind === 'glob' ? mergeRules(globs, incoming) : globs
  const nextRegexes = kind === 'regex' ? mergeRules(regexes, incoming) : regexes

  /** 发起时的输入、类型与两份词表是否都还保持原样 */
  const unchanged = () => {
    if (presetKind.value !== kind) return false
    if (presetRuleInput.value !== inputSnapshot) return false
    const cur = formData.value?.share_sync
    if (!cur) return false
    return sameRuleList(normalizeRuleList(cur.exclude_preset_rules), globs)
        && sameRuleList(normalizeRuleList(cur.exclude_regex_preset_rules), regexes)
  }

  if (nextRegexes.length > 0 && kind === 'regex') {
    validatingPresets.value = true
    try {
      const resp = await validateExcludeRules({
        exclude_patterns: nextGlobs,
        exclude_regex_patterns: nextRegexes,
      })
      if (!unchanged()) return
      if (!resp.valid) {
        const baseLength = kind === 'regex' ? regexes.length : globs.length
        presetRuleError.value = resp.errors.length
            ? describeRuleErrorFrom(resp.errors[0], kind, baseLength)
            : '常用规则校验失败'
        return
      }
    } catch (e) {
      if (unchanged()) presetRuleError.value = ruleValidationUnavailable(e)
      return
    } finally {
      validatingPresets.value = false
    }
  }

  if (!unchanged()) return
  presetRuleError.value = null
  cfg.exclude_preset_rules = nextGlobs
  cfg.exclude_regex_preset_rules = nextRegexes
  presetRuleInput.value = ''
}

/** 后端不可用时给出可读文案，绝不把失败当成校验通过 */
function ruleValidationUnavailable(e: unknown): string {
  const detail = (e as Error)?.message
  return detail
      ? `无法校验常用规则：${detail}`
      : '无法校验常用规则：当前后端不支持正则校验'
}

/** textarea 回车 = 提交而非换行；输入法组词期间的回车（选字）不触发 */
function onPresetRuleEnter(e: Event) {
  const ke = e as KeyboardEvent
  if (ke.isComposing) return
  ke.preventDefault()
  void addPresetRules()
}

function removePresetRule(i: number) {
  const cfg = formData.value?.share_sync
  if (!cfg) return
  presetRuleError.value = null
  if (presetKind.value === 'regex') {
    const list = normalizeRuleList(cfg.exclude_regex_preset_rules)
    list.splice(i, 1)
    cfg.exclude_regex_preset_rules = list
    return
  }
  const list = normalizeRuleList(cfg.exclude_preset_rules)
  list.splice(i, 1)
  cfg.exclude_preset_rules = list
}
const showDirPicker = ref(false)

// 锚点导航
const contentRef = ref<HTMLElement>()
const settingsNavHost = inject<Ref<HTMLElement | null>>('settingsNavHost', ref(null))
const settingsActionsHost = inject<Ref<HTMLElement | null>>('settingsActionsHost', ref(null))
const navRef = ref<HTMLElement>()
const activeSection = ref('section-accounts')

const navItems = [
  { id: 'section-accounts', label: '账号管理', icon: User },
  { id: 'section-budget', label: '资源配额', icon: Management },
  { id: 'section-server', label: '服务器', icon: Monitor },
  { id: 'section-ui', label: '界面偏好', icon: Operation },
  { id: 'section-auth', label: '访问认证', icon: Lock },
  { id: 'section-download', label: '下载', icon: Download },
  { id: 'section-upload', label: '上传', icon: Upload },
  { id: 'section-conflict', label: '冲突策略', icon: Files },
  { id: 'section-transfer', label: '转存', icon: Share },
  { id: 'section-sharesync', label: '分享同步', icon: Refresh },
  { id: 'section-encryption', label: '加密', icon: Key },
  { id: 'section-backup', label: '自动备份', icon: Folder },
  { id: 'section-proxy', label: '网络代理', icon: Connection },
  { id: 'section-notification', label: '消息通知', icon: Bell },
  { id: 'section-plugin', label: '插件', icon: Connection },
  { id: 'section-about', label: '关于', icon: InfoFilled },
]

// 代理相关状态
const proxyType = ref<ProxyType>('none')
const proxyHost = ref('')
const proxyPort = ref(0)
const proxyUsername = ref('')
const proxyPassword = ref('')
const proxyAllowFallback = ref(true)

// 代理测试连接
const testingProxy = ref(false)

// 代理运行状态
const proxyRuntimeStatus = ref<ProxyRuntimeStatus>('no_proxy')
const proxyFlapCount = ref(0)
const proxyNextProbeIn = ref<number | null>(null)
let proxyStatusTimer: ReturnType<typeof setInterval> | null = null

// 加密相关状态
const encryptionStatus = ref<EncryptionStatus | null>(null)
const encryptionKey = ref('')
const keyAlgorithm = ref('AES-256-GCM')
const showKeyDialog = ref(false)
const showKey = ref(false)

// 导出解密数据相关状态
const exportingBundle = ref(false)
const exportingSeparate = ref(false)

// 自动备份相关状态
const watchCapability = ref<WatchCapability | null>(null)
const triggerConfig = ref<GlobalTriggerConfig>({
  upload_trigger: {
    watch_enabled: true,
    watch_debounce_ms: 3000,
    watch_recursive: true,
    fallback_interval_enabled: true,
    fallback_interval_minutes: 30,
    fallback_scheduled_enabled: true,
    fallback_scheduled_hour: 2,
    fallback_scheduled_minute: 0,
  },
  download_trigger: {
    poll_mode: 'scheduled',
    poll_interval_minutes: 60,
    poll_scheduled_hour: 2,
    poll_scheduled_minute: 0,
  },
})
const uploadScheduledTime = ref<Date | null>(null)
const downloadScheduledTime = ref<Date | null>(null)

// 表单验证规则
const rules = reactive<FormRules<AppConfig>>({
  'server.host': [
    { required: true, message: '请输入监听地址', trigger: 'blur' },
  ],
  'server.port': [
    { required: true, message: '请输入监听端口', trigger: 'blur' },
    { type: 'number', min: 1, max: 65535, message: '端口范围: 1-65535', trigger: 'blur' },
  ],
  'download.download_dir': [
    { required: true, message: '请输入下载目录', trigger: 'blur' },
    {
      validator: (_rule: any, value: any, callback: any) => {
        if (!value) {
          callback(new Error('请输入下载目录'))
          return
        }
        // 检查是否为绝对路径
        // Windows: 以盘符开头 (如 C:\, D:\) 或 UNC路径 (\\server\share)
        // Linux/Mac: 以 / 开头
        const isWindowsAbsolute = /^[A-Za-z]:\\/.test(value) || /^\\\\/.test(value)
        const isUnixAbsolute = /^\//.test(value)

        if (!isWindowsAbsolute && !isUnixAbsolute) {
          callback(new Error('请输入绝对路径（Windows: D:\\Downloads, Linux: /app/downloads）'))
          return
        }
        callback()
      },
      trigger: 'blur'
    }
  ],
  'download.max_global_threads': [
    { required: true, message: '请选择全局最大线程数', trigger: 'change' },
    { type: 'number', min: 1, max: 20, message: '线程数范围: 1-20', trigger: 'change' },
  ],
  'download.max_concurrent_tasks': [
    { required: true, message: '请选择最大同时下载数', trigger: 'change' },
    { type: 'number', min: 1, max: 10, message: '同时下载数范围: 1-10', trigger: 'change' },
  ],
  'download.max_retries': [
    { required: true, message: '请输入最大重试次数', trigger: 'blur' },
    { type: 'number', min: 0, max: 10, message: '重试次数范围: 0-10', trigger: 'blur' },
  ],
  'upload.max_global_threads': [
    { required: true, message: '请选择上传全局最大线程数', trigger: 'change' },
    { type: 'number', min: 1, max: 20, message: '线程数范围: 1-20', trigger: 'change' },
  ],
  'upload.max_concurrent_tasks': [
    { required: true, message: '请选择最大同时上传数', trigger: 'change' },
    { type: 'number', min: 1, max: 10, message: '同时上传数范围: 1-10', trigger: 'change' },
  ],
  'upload.max_retries': [
    { required: true, message: '请输入最大重试次数', trigger: 'blur' },
    { type: 'number', min: 0, max: 10, message: '重试次数范围: 0-10', trigger: 'blur' },
  ],
})

// 加载配置
async function loadConfig() {
  loading.value = true
  try {
    const config = await configStore.fetchConfig()
    formData.value = JSON.parse(JSON.stringify(config)) // 深拷贝

    // 初始化冲突策略配置（如果不存在则使用默认值）
    if (formData.value && !formData.value.conflict_strategy) {
      formData.value.conflict_strategy = {
        default_upload_strategy: 'smart_dedup' as UploadConflictStrategy,
        default_download_strategy: 'overwrite' as DownloadConflictStrategy
      }
    }

    // 初始化分享同步配置（老后端不返回该段 / 缺新字段时兜底为空词表）
    if (formData.value && !formData.value.share_sync) {
      formData.value.share_sync = { exclude_preset_rules: [], exclude_regex_preset_rules: [] }
    } else if (formData.value?.share_sync) {
      formData.value.share_sync.exclude_preset_rules =
          normalizeRuleList(formData.value.share_sync.exclude_preset_rules)
      formData.value.share_sync.exclude_regex_preset_rules =
          normalizeRuleList(formData.value.share_sync.exclude_regex_preset_rules)
    }

    // 初始化消息通知（老后端不返回该段时用默认值）
    if (formData.value) {
      formData.value.notification = normalizeNotificationConfig(formData.value.notification)
    }

    // 初始化界面偏好（老后端不返回该段时用默认值）
    if (formData.value) {
      formData.value.ui = {
        remember_netdisk_path: formData.value.ui?.remember_netdisk_path ?? true,
        account_quick_bar: formData.value.ui?.account_quick_bar ?? false,
        highlight_dead_shares: formData.value.ui?.highlight_dead_shares ?? true,
        disable_dead_share_actions: formData.value.ui?.disable_dead_share_actions ?? false,
      }
    }

    // 初始化代理配置状态
    if (formData.value?.network?.proxy) {
      const p = formData.value.network.proxy
      proxyType.value = p.proxy_type || 'none'
      proxyHost.value = p.host || ''
      proxyPort.value = p.port || 0
      proxyUsername.value = p.username || ''
      proxyPassword.value = p.password || ''
      proxyAllowFallback.value = p.allow_fallback !== false
    } else {
      proxyType.value = 'none'
      proxyHost.value = ''
      proxyPort.value = 0
      proxyUsername.value = ''
      proxyPassword.value = ''
      proxyAllowFallback.value = true
    }

    // 同时加载推荐配置
    try {
      recommended.value = await getRecommendedConfig()
    } catch (error) {
      console.warn('获取推荐配置失败:', error)
    }

    // 加载转存配置
    try {
      const transferConfig = await getTransferConfig()
      transferBehavior.value = transferConfig.default_behavior || 'transfer_only'
    } catch (error) {
      console.warn('获取转存配置失败:', error)
    }

    // 根据代理配置决定是否启动状态轮询
    if (proxyType.value !== 'none') {
      startProxyStatusPolling()
    } else {
      stopProxyStatusPolling()
    }
  } catch (error: any) {
    ElMessage.error('加载配置失败: ' + (error.message || '未知错误'))
  } finally {
    loading.value = false
    nextTick(locateTab)
  }
}

// ==================== 清理残留临时目录 ====================
const tempCleanupDialogVisible = ref(false)
const tempCleanupIncludeForeign = ref(false)
const cleaningTempDirs = ref(false)

function openTempCleanupDialog() {
  tempCleanupIncludeForeign.value = false
  tempCleanupDialogVisible.value = true
}

async function handleCleanupTempDirs() {
  cleaningTempDirs.value = true
  try {
    const result = await cleanupOrphanedTempDirs(tempCleanupIncludeForeign.value)
    const parts = [`已清理 ${result.deleted_count} 个残留目录`]
    if (result.failed_paths.length > 0) {
      parts.push(`${result.failed_paths.length} 个清理失败，可稍后重试`)
    }
    if (result.foreign_namespace_skipped > 0) {
      parts.push(`另有 ${result.foreign_namespace_skipped} 组其他实例的目录未清理，如确认不再使用可勾选"同时清理其他实例留下的目录"`)
    }
    const message = parts.join('；')
    if (result.failed_paths.length > 0 || result.foreign_namespace_skipped > 0) {
      ElMessage.warning({ message, duration: 8000 })
    } else {
      ElMessage.success(message)
    }
    tempCleanupDialogVisible.value = false
  } catch (error: any) {
    if (error && typeof error.code === 'number') {
      // 业务错误（code≠0）拦截器不弹提示，这里统一提示
      ElMessage.error('清理失败: ' + (error.message || '未知错误'))
    } else {
      // 网络错误 / 超时：拦截器已提示过错误本身。残留很多时清理可能超过请求超时，
      // 但后端仍会在后台继续完成，提示用户稍后再看，避免反复点击
      ElMessage.info({
        message: '若残留目录较多，清理可能仍在后台进行，请过几分钟再点一次确认是否已清理完',
        duration: 8000,
      })
    }
  } finally {
    cleaningTempDirs.value = false
  }
}

// 恢复推荐配置
async function handleReset() {
  try {
    await ElMessageBox.confirm(
        '确定要恢复为推荐配置吗？这将根据您的VIP等级应用最佳配置。',
        '提示',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning',
        }
    )

    resetting.value = true
    await resetToRecommended()
    ElMessage.success('已恢复为推荐配置')

    // 重新加载配置
    await loadConfig()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('恢复配置失败: ' + (error.message || '未知错误'))
    }
  } finally {
    resetting.value = false
  }
}

// 保存配置
async function handleSave() {
  if (!formRef.value || !formData.value) return

  try {
    // 验证表单
    await formRef.value.validate()

    // 代理启用时验证必填字段
    if (proxyType.value !== 'none') {
      if (!proxyHost.value || !proxyHost.value.trim()) {
        ElMessage.error('代理主机地址不能为空')
        return
      }
      if (!proxyPort.value || proxyPort.value <= 0) {
        ElMessage.error('代理端口不能为空')
        return
      }
    }

    // 消息通知：去掉未填写名称的请求头（后端会拒绝空名称）
    if (formData.value.notification) {
      formData.value.notification.webhook.headers =
          formData.value.notification.webhook.headers.filter((h) => h.name.trim() !== '')
    }

    saving.value = true
    // 同步代理配置到 formData
    if (!formData.value.network) {
      formData.value.network = { proxy: { proxy_type: 'none', host: '', port: 0 } }
    }
    formData.value.network.proxy = {
      proxy_type: proxyType.value,
      host: proxyHost.value,
      port: proxyPort.value,
      username: proxyUsername.value || undefined,
      password: proxyPassword.value || undefined,
      allow_fallback: proxyAllowFallback.value,
    }
    await configStore.saveConfig(formData.value)

    // 同时保存转存配置
    try {
      await updateTransferConfig({ default_behavior: transferBehavior.value })
    } catch (error) {
      console.warn('保存转存配置失败:', error)
    }

    // 同时保存自动备份触发配置
    try {
      await updateTriggerConfig({
        upload_trigger: triggerConfig.value.upload_trigger,
        download_trigger: triggerConfig.value.download_trigger,
      })
    } catch (error) {
      console.warn('保存自动备份触发配置失败:', error)
    }

    ElMessage.success(proxyType.value !== 'none' ? '代理配置已保存并生效' : '配置已保存')

    // 根据代理类型启动/停止状态轮询
    if (proxyType.value !== 'none') {
      startProxyStatusPolling()
    } else {
      stopProxyStatusPolling()
    }

    // 重新加载推荐配置以更新警告
    try {
      recommended.value = await getRecommendedConfig()
    } catch (error) {
      console.warn('更新推荐配置失败:', error)
    }
  } catch (error: any) {
    // 提取详细的错误消息
    let errorMessage = '未知错误'

    if (error.response?.data?.details) {
      // 后端返回的详细错误信息在 response.data.details 中
      errorMessage = error.response.data.details
    } else if (error.response?.data?.message) {
      // 后端返回的通用错误消息
      errorMessage = error.response.data.message
    } else if (error.message) {
      // axios 默认的错误消息
      errorMessage = error.message
    }

    ElMessage.error('保存配置失败: ' + errorMessage)
  } finally {
    saving.value = false
  }
}

// 选择下载目录
function handleSelectDownloadDir() {
  showDirPicker.value = true
}

// 目录选择确认
function handleDirConfirm(path: string) {
  if (formData.value && path) {
    formData.value.download.download_dir = path
    ElMessage.success('已选择目录: ' + path)
  }
  showDirPicker.value = false
}

// 代理类型变更
function handleProxyTypeChange(val: ProxyType) {
  if (val === 'none') {
    proxyHost.value = ''
    proxyPort.value = 0
    proxyUsername.value = ''
    proxyPassword.value = ''
  }
}

// 测试代理连接
async function handleTestProxy() {
  if (!proxyHost.value || !proxyPort.value) {
    ElMessage.warning('请先填写代理主机和端口')
    return
  }
  testingProxy.value = true
  try {
    const resp = await testProxyConnection({
      proxy_type: proxyType.value,
      host: proxyHost.value,
      port: proxyPort.value,
      username: proxyUsername.value || undefined,
      password: proxyPassword.value || undefined,
      allow_fallback: proxyAllowFallback.value,
    })
    if (resp.success) {
      ElMessage.success(`代理连接成功，延迟 ${resp.latency_ms}ms`)
    } else {
      ElMessage.error(`代理连接失败: ${resp.error}`)
    }
  } catch (e: any) {
    ElMessage.error(e.message || '测试请求失败')
  } finally {
    testingProxy.value = false
  }
}

// 获取代理运行状态
async function fetchProxyStatus() {
  try {
    const resp = await getProxyStatus()
    proxyRuntimeStatus.value = resp.status
    proxyFlapCount.value = resp.flap_count
    proxyNextProbeIn.value = resp.next_probe_in_secs
  } catch {
    // 静默失败，不影响用户操作
  }
}

// 启动代理状态轮询（5秒间隔）
function startProxyStatusPolling() {
  stopProxyStatusPolling()
  fetchProxyStatus()
  proxyStatusTimer = setInterval(fetchProxyStatus, 5000)
}

// 停止代理状态轮询
function stopProxyStatusPolling() {
  if (proxyStatusTimer) {
    clearInterval(proxyStatusTimer)
    proxyStatusTimer = null
  }
}

// 加载加密状态
async function loadEncryptionStatus() {
  try {
    encryptionStatus.value = await getEncryptionStatus()
  } catch (error) {
    console.warn('获取加密状态失败:', error)
  }
}

// 加载文件监听能力
async function loadWatchCapability() {
  try {
    watchCapability.value = await getWatchCapability()
  } catch (error) {
    console.warn('获取文件监听能力失败:', error)
  }
}

// 加载触发配置
async function loadTriggerConfig() {
  try {
    const config = await getTriggerConfig()
    triggerConfig.value = config

    // 初始化时间选择器的值
    uploadScheduledTime.value = new Date()
    uploadScheduledTime.value.setHours(config.upload_trigger.fallback_scheduled_hour)
    uploadScheduledTime.value.setMinutes(config.upload_trigger.fallback_scheduled_minute)

    downloadScheduledTime.value = new Date()
    downloadScheduledTime.value.setHours(config.download_trigger.poll_scheduled_hour)
    downloadScheduledTime.value.setMinutes(config.download_trigger.poll_scheduled_minute)
  } catch (error) {
    console.warn('获取触发配置失败:', error)
  }
}

// 处理触发配置变更
async function handleTriggerConfigChange() {
  try {
    await updateTriggerConfig({
      upload_trigger: triggerConfig.value.upload_trigger,
      download_trigger: triggerConfig.value.download_trigger,
    })
    ElMessage.success('自动备份触发配置已更新')
  } catch (error: any) {
    ElMessage.error('更新触发配置失败: ' + (error.message || '未知错误'))
  }
}

// 处理上传定时时间变更
function handleUploadScheduledTimeChange(time: Date | null) {
  if (time) {
    triggerConfig.value.upload_trigger.fallback_scheduled_hour = time.getHours()
    triggerConfig.value.upload_trigger.fallback_scheduled_minute = time.getMinutes()
    handleTriggerConfigChange()
  }
}

// 处理下载定时时间变更
function handleDownloadScheduledTimeChange(time: Date | null) {
  if (time) {
    triggerConfig.value.download_trigger.poll_scheduled_hour = time.getHours()
    triggerConfig.value.download_trigger.poll_scheduled_minute = time.getMinutes()
    handleTriggerConfigChange()
  }
}

// 生成密钥
async function handleGenerateKey() {
  try {
    const key = await generateEncryptionKey(keyAlgorithm.value)
    encryptionKey.value = key
    showKeyDialog.value = true
    await loadEncryptionStatus()
    ElMessage.success('密钥生成成功，请妥善保管')
  } catch (error: any) {
    ElMessage.error('生成密钥失败: ' + (error.message || '未知错误'))
  }
}

// 导入密钥
async function handleImportKey() {
  if (!encryptionKey.value) {
    ElMessage.warning('请输入密钥')
    return
  }
  try {
    await importEncryptionKey(encryptionKey.value, keyAlgorithm.value)
    encryptionKey.value = ''
    await loadEncryptionStatus()
    ElMessage.success('密钥导入成功')
  } catch (error: any) {
    ElMessage.error('导入密钥失败: ' + (error.message || '未知错误'))
  }
}

// 导出密钥
async function handleExportKey() {
  try {
    const key = await exportEncryptionKey()
    encryptionKey.value = key
    showKeyDialog.value = true
  } catch (error: any) {
    ElMessage.error('导出密钥失败: ' + (error.message || '未知错误'))
  }
}

// 删除密钥
async function handleDeleteKey() {
  try {
    await ElMessageBox.confirm(
        '确定要删除加密密钥吗？删除后将无法解密已加密的文件！',
        '危险操作',
        {
          confirmButtonText: '确定删除',
          cancelButtonText: '取消',
          type: 'error',
        }
    )
    await deleteEncryptionKey()
    await loadEncryptionStatus()
    ElMessage.success('密钥已删除')
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('删除密钥失败: ' + (error.message || '未知错误'))
    }
  }
}

// 导出解密数据包
async function handleExportDecryptBundle() {
  try {
    // 显示风险提示对话框
    await ElMessageBox.confirm(
        '导出的数据包包含敏感的加密密钥和文件映射信息。\n\n请注意：\n• 妥善保管导出的文件，避免泄露\n• 不要将文件上传到公共网络或分享给他人\n• 建议将文件存储在安全的离线位置',
        '安全提示',
        {
          confirmButtonText: '我已了解，继续导出',
          cancelButtonText: '取消',
          type: 'warning',
        }
    )

    exportingBundle.value = true
    await exportDecryptBundle()
    ElMessage.success('解密数据包导出成功')
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('导出失败: ' + (error.message || '未知错误'))
    }
  } finally {
    exportingBundle.value = false
  }
}

// 分别导出密钥或映射
async function handleSeparateExport(command: string) {
  try {
    // 显示风险提示对话框
    await ElMessageBox.confirm(
        command === 'keys'
            ? '导出的密钥文件包含敏感的加密密钥信息。\n\n请注意：\n• 妥善保管导出的文件，避免泄露\n• 密钥丢失将无法解密已加密的文件'
            : '导出的映射文件包含文件名和路径的对应关系。\n\n请注意：\n• 映射文件需要配合密钥文件使用\n• 妥善保管，避免泄露文件结构信息',
        '安全提示',
        {
          confirmButtonText: '我已了解，继续导出',
          cancelButtonText: '取消',
          type: 'warning',
        }
    )

    exportingSeparate.value = true
    if (command === 'keys') {
      await downloadKeysJson()
      ElMessage.success('密钥配置导出成功')
    } else if (command === 'mapping') {
      await downloadMappingJson()
      ElMessage.success('映射数据导出成功')
    }
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('导出失败: ' + (error.message || '未知错误'))
    }
  } finally {
    exportingSeparate.value = false
  }
}

// 复制到剪贴板
function copyToClipboard(text: string) {
  navigator.clipboard.writeText(text)
  ElMessage.success('已复制到剪贴板')
}

// 格式化日期
function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleString('zh-CN')
}

// 仅滚动长表单，保持工具栏和目录的位置。
function scrollToSection(id: string, smooth = true) {
  const root = contentRef.value
  const section = document.getElementById(id)
  if (!root || !section) return
  const top = section.getBoundingClientRect().top - root.getBoundingClientRect().top + root.scrollTop
  const animate = smooth && Math.abs(top - root.scrollTop) < root.clientHeight * 2 &&
      !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  root.scrollTo({ top, behavior: animate ? 'smooth' : 'instant' })
}

function syncActiveSection() {
  const root = contentRef.value
  if (!root) return
  const threshold = root.getBoundingClientRect().top + 48
  const passed = navItems.filter(({ id }) => {
    const section = document.getElementById(id)
    return section && section.getBoundingClientRect().top <= threshold
  })
  activeSection.value = passed.at(-1)?.id || navItems[0].id
}

// 只移动目录自身，避免 scrollIntoView 把外层工具栏带出屏幕。
watch(activeSection, () => {
  const nav = navRef.value
  const button = nav?.querySelector<HTMLElement>('[aria-current]')
  if (!nav || !button) return
  const bounds = nav.getBoundingClientRect()
  const row = button.getBoundingClientRect()
  if (row.top < bounds.top) nav.scrollTop += row.top - bounds.top
  if (row.bottom > bounds.bottom) nav.scrollTop += row.bottom - bounds.bottom
}, { flush: 'post' })

function locateTab() {
  const id = `section-${route.query.tab}`
  if (navItems.some(item => item.id === id)) scrollToSection(id, false)
}
watch(() => route.query.tab, locateTab)

onMounted(() => {
  loadConfig()
  void loadRuleCapabilities()
  loadEncryptionStatus()
  loadWatchCapability()
  loadTriggerConfig()
})

onUnmounted(stopProxyStatusPolling)
</script>

<style scoped lang="scss">
.temp-cleanup-desc {
  margin: 0 0 12px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
}

.settings-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--el-bg-color);
}
.settings-actions {
  padding: 0;
  border: none;
  .el-select { margin-left: auto; }
}
.is-mobile .settings-actions { padding: 10px 16px; border-bottom: 1px solid var(--drive-divider); }
.settings-nav {
  height: 100%;
  overflow: auto;
  padding: 8px 14px 24px;
  button {
    display: flex;
    width: 100%;
    align-items: center;
    gap: 12px;
    padding: 0 14px;
    height: 38px;
    border: 0;
    border-radius: 6px;
    background: transparent;
    font: inherit;
    font-size: 14px;
    color: var(--drive-table-header-text);
    cursor: pointer;
    .el-icon { font-size: 18px; }
    &:hover { background: var(--drive-action-secondary); }
    &[aria-current] {
      color: var(--el-text-color-primary);
      background: var(--el-bg-color);
      box-shadow: 0 1px 5px rgb(0 0 0 / 10%);
      font-weight: 600;
    }
  }
}
.settings-content {
  flex: 1;
  min-height: 0;
  overflow: auto;
  scrollbar-gutter: stable;
  container-type: size;
  padding-inline: clamp(24px, 6vw, 110px);
  > .el-form { max-width: 1080px; margin: 0 auto; }
}
.settings-section {
  display: grid;
  grid-template-columns: minmax(145px, 29%) minmax(0, 1fr);
  gap: 24px;
  padding: 36px 0;
  border-bottom: 1px solid var(--drive-divider);
  > header {
    min-width: 0;
    p { margin-top: 12px; color: #717178; font-size: 13px; line-height: 1.65; }
  }
  > header .settings-notice { margin-top: 16px; }
  > h2, > header h2 { font-size: 20px; font-weight: 500; line-height: 32px; color: var(--el-text-color-primary); }
  &:last-child { min-height: 100cqh; align-content: start; border: 0; }
}
.settings-fields {
  min-width: 0;
  overflow-wrap: anywhere;
  :deep(.el-form-item) {
    margin-bottom: 0;
    padding: 20px 0;
    align-items: flex-start;
    &:first-child { padding-top: 0; }
    &:last-child { padding-bottom: 0; }
    & + .el-form-item { border-top: 1px solid var(--drive-divider); }
  }
  :deep(.el-form-item__label) { height: auto; font-size: 15px; color: var(--el-text-color-primary); }
  :deep(.el-form-item__content) { min-width: 0; }
  :deep(.el-form-item__content:has(> .el-button)), :deep(.settings-button-row) {
    justify-content: flex-end;
  }
  :deep(.settings-button-row) {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 16px;
    > .el-button { margin-left: 0; }
  }
  :deep(.el-empty__bottom) { width: 100%; text-align: right; }
  :deep(.settings-notice) { width: 100%; }
  :deep(.el-form-item:has(> .el-form-item__content > .el-switch:first-child)) {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    > .el-form-item__label { width: auto !important; padding-bottom: 0; }
    > .el-form-item__content { display: contents; }
    .form-tip { grid-column: 1 / -1; }
  }
  :deep(.el-checkbox:not(.el-table *)) { max-width: 100%; height: auto; white-space: normal; }
  :deep(.el-checkbox__label) { line-height: 1.6; }
  :deep(.el-radio) { max-width: 100%; margin-right: 0; }
  :deep(.el-radio__label) { white-space: normal; }
  :deep(.form-tip) {
    flex-basis: 100%;
    margin-top: 8px;
    color: #717178;
    line-height: 1.65;
    font-size: 13px;
    code { padding: 0 4px; background: var(--el-fill-color-light); border-radius: 3px; }
  }
  :deep(.el-divider__text.is-left) { font-size: 16px; padding-left: 0; left: 0; max-width: 100%; }

  // 保留 Element Plus 的组合输入框、焦点和校验描边。
  :deep(.el-input), :deep(.el-select), :deep(.el-textarea) { min-width: 0; }
  :deep(.el-input-group__prepend:has(> .el-icon)) { padding-inline: 12px; }
  :deep(.el-form-item__content > .el-select) { max-width: 320px; }
  :deep(.el-input-number) {
    --step-size: 30px;
    width: 144px;
    max-width: 100%;
    &.el-input-number--small { --step-size: 23px; width: 112px; }
    .el-input .el-input__wrapper {
      padding-left: 11px;
      padding-right: calc(2 * var(--step-size) + 6px);
    }
    .el-input__inner { text-align: left; font-variant-numeric: tabular-nums; }
    .el-input-number__increase, .el-input-number__decrease { width: var(--step-size); }
    .el-input-number__decrease {
      left: auto;
      right: calc(1px + var(--step-size));
      border-radius: 0;
      border-right: 0;
      border-left: var(--el-border);
    }
  }
  .with-action :deep(.el-form-item__content) {
    gap: 8px;
    > .el-input, > .el-select { flex: 1 1 190px; max-width: none; }
  }
  :deep(.el-radio-group) { gap: 4px 20px; }
  :deep(.el-radio-group:has(.el-radio-button)) { gap: 0; }
  :deep(.status-header), .capability-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-height: 32px;
    font-size: 15px;
  }
  :deep(.status-detail), .capability-detail {
    color: #717178;
    line-height: 1.65;
    font-size: 13px;
    margin-top: 8px;
  }
}
@container (max-width: 765px) {
  .settings-section { grid-template-columns: minmax(0, 1fr); padding: 24px 0; gap: 18px; }
}

// 分享同步：排除规则常用词表
.preset-rules-editor {
  width: 100%;
}

.preset-rules-tags {
  min-height: 24px;
}

.preset-rules-empty {
  font-size: 12px;
  color: #999;
}

.preset-rules-kind-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 8px;
  margin-bottom: 6px;
}

.preset-rules-error {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-color-danger);
  word-break: break-word;
}

.rule-kind {
  margin-right: 4px;
  padding: 0 3px;
  border-radius: 2px;
  background: rgba(0, 0, 0, 0.06);
  font-size: 11px;
}

.preset-rules-input-row {
  display: flex;
  justify-content: flex-end;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
  .el-textarea { flex: 1 1 160px; }
  .el-button { margin-left: 0; }
}

.input-with-button {
  display: flex;
  gap: 10px;
  width: 100%;

  .el-input {
    flex: 1;
  }
}

.membership-summary {
  padding: 4px 20px;
  margin-bottom: 16px;
  border-radius: 12px;
  background: var(--drive-sidebar);
  color: var(--el-text-color-primary);
  font-size: 15px;
  > div {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 16px;
    padding: 16px 0;
    & + div { border-top: 1px solid var(--drive-divider); }
  }
  dd { text-align: right; font-variant-numeric: tabular-nums; }
}

.about-content {
  .about-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 16px 0;
    border-bottom: 1px solid var(--drive-divider);
    &:first-child { padding-top: 0; line-height: 32px; }

    &:last-child {
      border-bottom: none;
    }

    .label {
      font-size: 15px;
      color: var(--el-text-color-primary);
    }

    .value {
      font-size: 14px;
      color: var(--el-text-color-regular);
    }

    .repo-link {
      color: var(--el-color-primary);
      text-decoration: none;
      word-break: break-all;

      &:hover {
        text-decoration: underline;
      }
    }
  }
}

.encryption-status {
  padding-bottom: 16px;
  border-bottom: 1px solid var(--drive-divider);
}
.encryption-form { margin-top: 16px; }
.key-input { font-family: monospace; }
.watch-capability {
  .capability-reason {
    font-size: 13px;
    color: #f56c6c;
    margin-top: 8px;
  }

  .capability-suggestion {
    font-size: 13px;
    color: #e6a23c;
    margin-top: 4px;
  }

}

.backup-divider {
  grid-column: 1 / -1;
  border: 0;
  border-top: 1px solid var(--drive-divider);
}
.backup-fields {
  .watch-capability { padding-bottom: 20px; border-bottom: 1px solid var(--drive-divider); }
  .el-form-item:has(+ .scan-option) { padding-bottom: 0; }
  .el-form-item.scan-option {
    padding-top: 12px;
    border-top: 0;
    :deep(.el-form-item__content) { justify-content: flex-end; }
    :deep(.el-date-editor) { width: 144px; }
  }
}

// =====================
// 移动端样式
// =====================
.is-mobile {
  .settings-content { padding: 0 16px; scrollbar-gutter: auto; }

  // 表单标签垂直布局
  :deep(.el-form-item) {
    flex-direction: column;
    align-items: flex-start;

    .el-form-item__label {
      width: 100% !important;
      text-align: left;
      padding-bottom: 8px;
    }

    .el-form-item__content {
      width: 100%;
    }
  }

  .membership-summary { padding-inline: 14px; font-size: 14px; }

  .about-content .about-item {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }

  .backup-fields .scan-option :deep(.el-date-editor) { width: 164px; }
  .settings-fields :deep(.el-input-number:not(.vip-rate *)) {
    --step-size: 38px;
    width: 164px;
    .el-input__wrapper { min-height: 40px; }
    .el-input__inner { font-size: 16px; }
  }
  .settings-fields :deep(.el-form-item__content > .el-select) { max-width: none; }
  .settings-fields :deep(.el-form-item__content) { margin-left: 0 !important; }
  @container (max-width: 450px) {
    .settings-fields :deep(.vip-rate .el-input-number) {
      --step-size: 36px;
      width: 144px;
      .el-input__wrapper { min-height: 38px; }
      .el-input__inner { font-size: 16px; }
    }
  }
  .preset-rules-input-row .el-textarea { flex-basis: 100%; }
  :deep(.el-date-editor.el-input) { max-width: 100%; }

}

// 代理运行状态指示器
.proxy-status-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
}

.probing-tag {
  animation: probing-blink 1.5s ease-in-out infinite;
}

@keyframes probing-blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.flap-count {
  font-size: 12px;
  color: #909399;
}
</style>
