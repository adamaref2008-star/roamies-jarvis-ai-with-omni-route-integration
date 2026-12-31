package dev.skyforge.ai.view;

import com.mojang.blaze3d.pipeline.TextureTarget;
import com.mojang.blaze3d.platform.Lighting;
import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.ByteBufferBuilder;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexSorting;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.forge.ScratchModel;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.renderer.FogRenderer;
import net.minecraft.client.renderer.LightTexture;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import org.joml.Matrix4f;

/** Inventory pictures of suit pieces, photographed from the pieces themselves, so they always look like what is worn. */
public final class Icons {
   private static final int BIG = 640, SMALL = 64;
   private static final Map<String, Icon> ALL = new HashMap<>();
   private static final ArrayDeque<Icon> WAITING = new ArrayDeque<>();
   private static TextureTarget studio;
   private static MultiBufferSource.BufferSource buffers;
   private static boolean broken;

   private static final class Icon {
      final String key;
      final Suit suit;
      final EquipmentSlot slot;
      final int paint;
      Object design;
      ResourceLocation picture;
      boolean waiting;

      Icon(String key, Suit suit, EquipmentSlot slot, int paint) {
         this.key = key;
         this.suit = suit;
         this.slot = slot;
         this.paint = paint;
      }
   }

   private Icons() {
   }

   /** Draws the piece's picture, or says no while there is none yet and the plain icon has to do. */
   public static boolean draw(GuiGraphics g, ItemStack stack, int x, int y) {
      if (broken || !(stack.getItem() instanceof SuitArmorItem item) || Minecraft.getInstance().level == null) {
         return false;
      }
      EquipmentSlot slot = item.getEquipmentSlot();
      int paint = SuitArmorItem.paint(stack);
      Icon i = ALL.computeIfAbsent(item.suit.id + "_" + slot.getName() + "_" + paint, k -> new Icon(k, item.suit, slot, paint));
      Object design = Forge.of(item.suit);
      if (Forge.slot(item.suit) >= 0 && design == null) {
         return false;
      }
      if ((i.picture == null || i.design != design) && !i.waiting) {
         i.waiting = true;
         i.design = design;
         WAITING.add(i);
      }
      if (i.picture == null) {
         return false;
      }
      RenderSystem.enableBlend();
      RenderSystem.defaultBlendFunc();
      g.pose().pushPose();
      g.pose().translate(0, 0, 150);
      g.blit(i.picture, x, y, 0, 0, 16, 16, 16, 16);
      g.pose().popPose();
      return true;
   }

   /** Between frames, when nothing else is being drawn: takes a few of the pictures that were asked for. */
   public static void frame() {
      for (int n = 0; n < 2 && !WAITING.isEmpty() && !broken; n++) {
         Icon i = WAITING.poll();
         i.waiting = false;
         try {
            take(i);
         } catch (Exception | LinkageError e) {
            broken = true;                             // the plain icons are still there
            org.slf4j.LoggerFactory.getLogger("skyforge").warn("No pictures for suit pieces", e);
         }
      }
   }

   /** New textures or a new world: everything is photographed again when it is next looked at. */
   public static void clear() {
      Minecraft mc = Minecraft.getInstance();
      ALL.values().forEach(i -> {
         if (i.picture != null) {
            mc.getTextureManager().release(i.picture);
         }
      });
      ALL.clear();
      WAITING.clear();
   }

   private static void take(Icon i) {
      Minecraft mc = Minecraft.getInstance();
      if (studio == null) {
         studio = new TextureTarget(BIG, BIG, true, Minecraft.ON_OSX);
         studio.setClearColor(0, 0, 0, 0);
         buffers = MultiBufferSource.immediate(new ByteBufferBuilder(1 << 18));
      }
      SuitModel m = ScratchModel.fresh(i.suit, i.slot);
      m.showOnly(i.slot);
      studio.clear(Minecraft.ON_OSX);
      studio.bindWrite(true);
      RenderSystem.backupProjectionMatrix();
      float half = i.slot == EquipmentSlot.LEGS ? 0.9F : 1.15F;
      RenderSystem.setProjectionMatrix(new Matrix4f().setOrtho(-half, half, half, -half, -10, 10), VertexSorting.ORTHOGRAPHIC_Z);
      var view = RenderSystem.getModelViewStack();
      view.pushMatrix();
      view.identity();
      RenderSystem.applyModelViewMatrix();
      FogRenderer.setupNoFog();
      Lighting.setupForEntityInInventory();
      boolean lights = HardSurface.lightsOnly;
      try {
         PoseStack pose = new PoseStack();
         pose.scale(1, 1, -1);
         pose.mulPose(Axis.XP.rotationDegrees(i.slot == EquipmentSlot.HEAD ? 14 : 10));
         pose.mulPose(Axis.YP.rotationDegrees(i.slot == EquipmentSlot.CHEST ? 24 : 32));
         pose.translate(0, switch (i.slot) {
            case HEAD -> -0.45F;
            case CHEST -> -0.35F;
            case LEGS -> -0.95F;
            default -> -1.2F;
         }, 0);
         HardSurface.lightsOnly = false;
         m.renderToBuffer(pose, buffers.getBuffer(RenderType.armorCutoutNoCull(SuitArmorItem.texture(i.suit, i.paint, false))), LightTexture.FULL_BRIGHT, OverlayTexture.NO_OVERLAY);
         buffers.endBatch();
         m.renderToBuffer(pose, buffers.getBuffer(SuitTypes.glow(SuitArmorItem.texture(i.suit, 0, true))), LightTexture.FULL_BRIGHT, OverlayTexture.NO_OVERLAY);
         buffers.endBatch();
         try (NativeImage shot = new NativeImage(BIG, BIG, false)) {
            RenderSystem.bindTexture(studio.getColorTextureId());
            shot.downloadTexture(0, false);
            DynamicTexture t = new DynamicTexture(develop(shot));
            t.setFilter(true, false);
            ResourceLocation at = ResourceLocation.fromNamespaceAndPath("skyforge", "icon/" + i.key);
            mc.getTextureManager().register(at, t);
            i.picture = at;
         }
      } finally {
         HardSurface.lightsOnly = lights;
         view.popMatrix();
         RenderSystem.applyModelViewMatrix();
         RenderSystem.restoreProjectionMatrix();
         Lighting.setupFor3DItems();
         mc.getMainRenderTarget().bindWrite(true);
      }
   }

   /** Crops to the piece, shrinks it cleanly and puts a dark line round it, as icons have. The shot is upside down. */
   private static NativeImage develop(NativeImage shot) {
      int x0 = BIG, y0 = BIG, x1 = 0, y1 = 0;
      for (int y = 0; y < BIG; y++) {
         for (int x = 0; x < BIG; x++) {
            if (shot.getPixelRGBA(x, y) >>> 24 > 127) {
               x0 = Math.min(x0, x);
               x1 = Math.max(x1, x + 1);
               y0 = Math.min(y0, y);
               y1 = Math.max(y1, y + 1);
            }
         }
      }
      NativeImage out = new NativeImage(SMALL, SMALL, true);
      if (x1 <= x0) {
         return out;
      }
      float step = Math.max(x1 - x0, y1 - y0) / (SMALL - 4F), left = (x0 + x1) / 2F - step * SMALL / 2, low = (y0 + y1) / 2F - step * SMALL / 2;
      boolean[] solid = new boolean[SMALL * SMALL];
      for (int y = 0; y < SMALL; y++) {
         for (int x = 0; x < SMALL; x++) {
            int n = 0, r = 0, g = 0, b = 0, all = 0;
            for (int v = (int)(low + y * step); v < Math.max((int)(low + y * step) + 1, (int)(low + (y + 1) * step)); v++) {
               for (int u = (int)(left + x * step); u < Math.max((int)(left + x * step) + 1, (int)(left + (x + 1) * step)); u++) {
                  all++;
                  if (u < 0 || v < 0 || u >= BIG || v >= BIG) {
                     continue;
                  }
                  int c = shot.getPixelRGBA(u, v);
                  if (c >>> 24 > 127) {
                     n++;
                     r += c & 255;
                     g += c >> 8 & 255;
                     b += c >> 16 & 255;
                  }
               }
            }
            if (n * 5 >= all * 2 && n > 0) {
               int at = SMALL - 1 - y;
               solid[at * SMALL + x] = true;
               out.setPixelRGBA(x, at, 0xFF000000 | lift(b / n) << 16 | lift(g / n) << 8 | lift(r / n));
            }
         }
      }
      for (int y = 0; y < SMALL; y++) {
         for (int x = 0; x < SMALL; x++) {
            if (!solid[y * SMALL + x] && (x > 0 && solid[y * SMALL + x - 1] || x < SMALL - 1 && solid[y * SMALL + x + 1] || y > 0 && solid[(y - 1) * SMALL + x] || y < SMALL - 1 && solid[(y + 1) * SMALL + x])) {
               out.setPixelRGBA(x, y, 0xE01A1412);
            }
         }
      }
      return out;
   }

   private static int lift(int c) {
      return Math.min(255, 8 + c * 112 / 100);
   }
}
