<script setup lang="ts">
import { onMounted, ref } from "vue";
const name = ref("");
onMounted(async () => {
  try {
    const response = await fetch("/api/auth/me", { cache: "no-store" });
    if (response.ok) name.value = (await response.json()).user.username;
  } catch { /* The blog stays readable while accounts are offline. */ }
});
</script>
<template>
  <a href="/api/auth/articles" target="_self" class="blog-account" @click.stop>文章库</a>
  <a href="/account" target="_self" class="blog-account" aria-label="博客账号中心" @click.stop>
    <span aria-hidden="true">◆</span> {{ name || "登录 / 注册" }}
  </a>
</template>
<style scoped>
.blog-account { display:block; margin-left:auto; flex:none; max-width:min(36vw, 180px);
  overflow:hidden; white-space:nowrap; text-overflow:ellipsis; color:#fff1bf; background:#322244;
  border:2px solid #8a6c9b; box-shadow:3px 3px #1a1028; padding:5px 12px;
  text-decoration:none; font:600 14px/1.45 system-ui; }
.blog-account span { color:#7cffcb; font-size:11px; }
.blog-account:hover,.blog-account:focus-visible { color:#ffdc69; border-color:#7cffcb; }
@media(max-width:700px){.blog-account{font-size:12px;padding:3px 7px}}
</style>
