package dev.skyforge.ai.motion;

import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.forge.Heart;
import dev.skyforge.ai.space.Climate;
import dev.skyforge.client.Draw;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;

/** What the weather does to the outside of a suit: frost creeping over the plates, metal glowing with heat, steam. */
public final class Weather<T extends LivingEntity, M extends HumanoidModel<T>> extends RenderLayer<T, M> {
   private static final class State {
      float ice, iceOld, heat, heatOld;
   }

   private static final Map<Integer, State> ALL = new HashMap<>();
   private static ResourceLocation frost, embers;

   public Weather(RenderLayerParent<T, M> parent) {
      super(parent);
   }

   static void clear() {
      ALL.clear();
   }

   static void tick(Minecraft mc) {
      for (Player p : mc.level.players()) {
         Suit suit = SuitHelper.active(p);
         if (suit == null) {
            ALL.remove(p.getId());
            continue;
         }
         State s = ALL.computeIfAbsent(p.getId(), k -> new State());
         s.iceOld = s.ice;
         s.heatOld = s.heat;
         float t = Climate.outside(p);
         double pace = p.position().distanceTo(new net.minecraft.world.phys.Vec3(p.xo, p.yo, p.zo));
         // air rubs hot at the top gears, and coming down out of the sky
         float rub = p.getY() > 200 && p.getY() - p.yo < -1.2 ? 0.55F : pace > 4 && pace < 12 ? 0.3F : 0;
         float ice = p.isInWater() || t > 0 ? 0 : Mth.clamp((-t - 12) / 110 + (t < Climate.COLD ? 0.22F : 0), 0, 1);
         float heat = suit == Suit.CINDER ? 0 : Math.max(rub, t > Climate.HOT ? Mth.clamp((t - Climate.HOT) / 480 + 0.12F, 0, 1) : 0);
         if (p.isInWater() && s.heat > 0.12F) {
            for (int i = 0; i < 4; i++) {
               Puffs.add(new net.minecraft.world.phys.Vec3(p.getX() + p.getRandom().nextGaussian() * 0.35, p.getY() + p.getRandom().nextDouble() * 1.8, p.getZ() + p.getRandom().nextGaussian() * 0.35), new net.minecraft.world.phys.Vec3(0, 0.1, 0), 0.02F, 0.14F, 0.55F, 24, 0, 0.95F, 0.45F);
            }
         }
         s.ice += (ice - s.ice) * (ice > s.ice ? 0.012F : 0.05F);
         s.heat += (heat - s.heat) * (heat > s.heat ? 0.05F : p.isInWater() ? 0.2F : 0.015F);
         if (p == mc.player && mc.options.getCameraType().isFirstPerson()) {
            continue;                              // they would be born on the lens
         }
         if (s.ice > 0.35F && p.getRandom().nextFloat() < 0.25F * s.ice) {
            // the jets shake a little of it loose
            mc.level.addParticle(ParticleTypes.SNOWFLAKE, p.getX() + p.getRandom().nextGaussian() * 0.3, p.getY() + 0.3 + p.getRandom().nextDouble() * 1.4, p.getZ() + p.getRandom().nextGaussian() * 0.3, 0, -0.03, 0);
         }
         if (s.heat > 0.3F && p.getRandom().nextFloat() < 0.3F * s.heat) {
            mc.level.addParticle(ParticleTypes.SMALL_FLAME, p.getX() + p.getRandom().nextGaussian() * 0.3, p.getY() + 0.3 + p.getRandom().nextDouble() * 1.4, p.getZ() + p.getRandom().nextGaussian() * 0.3, 0, 0.03, 0);
         }
      }
   }

   private static float noise(int x, int y, int cell, int seed) {
      float fx = x / (float)cell, fy = y / (float)cell;
      int ix = (int)fx, iy = (int)fy, m = 128 / cell;
      float u = fx - ix, v = fy - iy;
      u = u * u * (3 - 2 * u);
      v = v * v * (3 - 2 * v);
      return Mth.lerp(v, Mth.lerp(u, spot(ix % m, iy % m, seed), spot((ix + 1) % m, iy % m, seed)), Mth.lerp(u, spot(ix % m, (iy + 1) % m, seed), spot((ix + 1) % m, (iy + 1) % m, seed)));
   }

   private static float spot(int x, int y, int seed) {
      int n = x * 374761393 + y * 668265263 + seed * 1274126177;
      n = (n ^ n >>> 13) * 1274126177;
      return ((n ^ n >>> 16) & 0xFFFF) / 65535F;
   }

   private static ResourceLocation make(String name, boolean cold) {
      NativeImage img = new NativeImage(128, 128, false);
      for (int y = 0; y < 128; y++) {
         for (int x = 0; x < 128; x++) {
            float n = noise(x, y, 8, 3) * 0.5F + noise(x, y, 4, 7) * 0.3F + noise(x, y, 2, 9) * 0.2F, fine = spot(x, y, 5);
            if (cold) {
               float vein = 1 - Math.min(1, Math.abs(noise(x, y, 8, 21) - 0.5F) * 9);
               int a = (int)(255 * Mth.clamp((n - 0.36F) * 2.4F + vein * 0.35F + fine * 0.15F, 0, 1)), k = 225 + (int)(30 * fine);
               img.setPixelRGBA(x, y, a << 24 | 255 << 16 | k << 8 | k - 14);
            } else {
               float h = Mth.clamp((n - 0.34F) * 2.6F, 0, 1);
               img.setPixelRGBA(x, y, 0xFF000000 | (int)(40 * h * h) << 16 | (int)(130 * h * h) << 8 | (int)(255 * h));
            }
         }
      }
      ResourceLocation at = ResourceLocation.fromNamespaceAndPath("skyforge", "weather/" + name);
      Minecraft.getInstance().getTextureManager().register(at, new DynamicTexture(img));
      return at;
   }

   @SuppressWarnings("unchecked")
   @Override
   public void render(PoseStack pose, MultiBufferSource buffers, int light, T e, float limbSwing, float limbAmount, float partial, float age, float headYaw, float headPitch) {
      if (!(e instanceof Player) || e.isInvisible()) {
         return;
      }
      Heart.worn(pose, buffers, light, getParentModel().body, e, age);
      State s = ALL.get(e.getId());
      if (s == null) {
         return;
      }
      float ice = Mth.lerp(partial, s.iceOld, s.ice), heat = Mth.lerp(partial, s.heatOld, s.heat);
      if (ice < 0.03F && heat < 0.03F) {
         return;
      }
      if (frost == null) {
         frost = make("frost", true);
         embers = make("embers", false);
      }
      HardSurface.coarse = true;
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         Suit suit = SuitHelper.worn(e, slot);
         if (suit == null || suit == Suit.RIG) {
            continue;
         }
         SuitModel m = SuitRender.model(suit, slot, e);
         getParentModel().copyPropertiesTo((HumanoidModel<T>)(HumanoidModel<?>)m);
         m.showOnly(slot);
         if (ice >= 0.03F) {
            m.renderToBuffer(pose, buffers.getBuffer(RenderType.entityTranslucent(frost)), light, OverlayTexture.NO_OVERLAY, (int)(235 * Math.min(1, ice * 1.15F)) << 24 | 0xFFFFFF);
         }
         if (heat >= 0.03F) {
            // hottest where the air hits first: gauntlets, boots and helmet
            float k = Math.min(1, heat * (slot == EquipmentSlot.CHEST ? 0.8F : 1.1F)) * (0.9F + 0.1F * Mth.sin(age * 0.4F));
            int c = (int)(255 * k);
            m.renderToBuffer(pose, buffers.getBuffer(SuitTypes.glow(embers)), 15728640, OverlayTexture.NO_OVERLAY, 0xFF000000 | c << 16 | c << 8 | c);
         }
      }
      HardSurface.coarse = false;
      if (heat > 0.4F) {
         VertexConsumer vc = Gfx.energy(buffers);
         pose.pushPose();
         pose.translate(0, 0.6F, 0);
         Draw.orb(vc, pose, 0.95F, 0xFF6A1E, (heat - 0.4F) * 0.22F);
         pose.popPose();
      }
   }
}
