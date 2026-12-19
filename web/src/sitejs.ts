import { OS_NAME_JS } from "./views/public";

/**
 * 全站共用的前端腳本，由 /site.js 提供。
 * 頁面不放行內腳本，CSP 才能只允許 script-src 'self'。
 * 每段先檢查該頁有沒有對應元素，沒有就略過。
 */
export const SITE_JS = `(function(){
var $=function(id){return document.getElementById(id)};

var menu=document.querySelector('header .menu');
if(menu)menu.addEventListener('click',function(){var h=menu.closest('header');menu.setAttribute('aria-expanded',h.classList.toggle('open'))});

if($('osname')){var name=(${OS_NAME_JS})(navigator);
if(name){$('osname').textContent=name;$('osnote').hidden=false;
var dl=$('dl');dl.hidden=true;$('showdl').addEventListener('click',function(e){e.preventDefault();dl.hidden=false;e.target.remove()})}}

if($('copy'))$('copy').addEventListener('click',function(e){navigator.clipboard.writeText($('cmd').textContent).then(function(){e.target.textContent='已複製'})});

if($('tabs')&&$('results'))$('tabs').addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;
document.querySelectorAll('#tabs button').forEach(function(x){x.classList.toggle('on',x===b)});var f=b.dataset.f;
document.querySelectorAll('#results tr[data-s]').forEach(function(r){r.hidden=f&&r.dataset.s!==f})});

var q=$('q');
if(q){var groups=document.querySelectorAll('details[data-group]');
var narrow=matchMedia('(max-width:720px)').matches;
if(narrow)groups.forEach(function(g){g.open=false});
q.addEventListener('input',function(){var v=q.value.trim().toLowerCase();
document.querySelectorAll('tr[data-q]').forEach(function(r){r.hidden=v&&!r.dataset.q.includes(v)});
groups.forEach(function(g){var any=!!g.querySelector('tr[data-q]:not([hidden])');g.hidden=!any;g.open=v?any:!narrow});
document.querySelectorAll('section[data-sec]').forEach(function(s){s.hidden=!s.querySelector('details[data-group]:not([hidden])')})})}
})();
`;
