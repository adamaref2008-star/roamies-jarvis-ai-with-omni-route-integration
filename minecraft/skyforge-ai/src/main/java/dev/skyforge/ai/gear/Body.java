package dev.skyforge.ai.gear;

import com.google.gson.JsonObject;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.Holder;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.Mth;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectCategory;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.ai.attributes.Attribute;
import net.minecraft.world.entity.ai.attributes.AttributeInstance;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.phys.AABB;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.entity.living.LivingEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredRegister;

/** What the technology does to the one inside it: how big they are, what a dirty core leaves in the blood, and the serum. */
public final class Body {
   private static final String SIZE = "skyforge_size", TOXIN = "skyforge_toxin";
   private static final ResourceLocation MARK = ResourceLocation.fromNamespaceAndPath("skyforge", "resize");
   public static final float SMALL = 0.3F, BIG = 2;
   /** Seconds in a suit until the worst of it, for a Scrap and for a Flux core; and to be rid of it all again. */
   private static final float SCRAP = 15 * 60, FLUX = 60 * 60, CLEAN = 6 * 60;

   private static final DeferredRegister<MobEffect> EFFECTS = DeferredRegister.create(Registries.MOB_EFFECT, "skyforge");
   public static final DeferredHolder<MobEffect, MobEffect> SICK = EFFECTS.register("core_sickness", () -> new Plain(MobEffectCategory.HARMFUL, 0x9BD63A)
      .addAttributeModifier(Attributes.MAX_HEALTH, id("core_sickness"), -4, AttributeModifier.Operation.ADD_VALUE)
      .addAttributeModifier(Attributes.MOVEMENT_SPEED, id("core_sickness"), -0.08, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL));
   public static final DeferredHolder<MobEffect, MobEffect> EMBER = EFFECTS.register("ember", () -> new Plain(MobEffectCategory.BENEFICIAL, 0xFF7A2A)
      .addAttributeModifier(Attributes.ATTACK_DAMAGE, id("ember"), 3, AttributeModifier.Operation.ADD_VALUE)
      .addAttributeModifier(Attributes.MOVEMENT_SPEED, id("ember"), 0.15, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL));
   private static GameRules.Key<GameRules.BooleanValue> poison;

   private static final Map<UUID, Float> NOW = new HashMap<>();       // the size on the way from one to the next
   private static final Map<UUID, Integer> TOLD = new HashMap<>();
   /** How much of it is in the player's own blood, 0 to 100, as the server last said. */
   public static int toxin;

   private static final class Plain extends MobEffect {
      Plain(MobEffectCategory kind, int colour) {
         super(kind, colour);
      }
   }

   private Body() {
   }

   private static ResourceLocation id(String name) {
      return ResourceLocation.fromNamespaceAndPath("skyforge", name);
   }

   static void register(IEventBus bus) {
      EFFECTS.register(bus);
      poison = GameRules.register("skyforgeCorePoison", GameRules.Category.PLAYER, GameRules.BooleanValue.create(true));
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p && p.isAlive()) {
            grow(p);
            if (p.tickCount % 20 == 0) {
               blood(p);
               burn(p);
            }
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> {
         NOW.remove(e.getEntity().getUUID());
         TOLD.remove(e.getEntity().getUUID());
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerRespawnEvent e) -> {
         NOW.remove(e.getEntity().getUUID());
         TOLD.remove(e.getEntity().getUUID());
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.Clone e) -> {
         if (!e.isWasDeath()) {                      // back from the End: still the same body
            var from = e.getOriginal().getPersistentData();
            e.getEntity().getPersistentData().putInt(SIZE, from.getInt(SIZE));
            e.getEntity().getPersistentData().putFloat(TOXIN, from.getFloat(TOXIN));
         }
      });
      NeoForge.EVENT_BUS.addListener((LivingEvent.LivingVisibilityEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && size(p) < 0) {
            e.modifyVisibility(0.35);                 // who looks for something the size of a chicken?
         }
      });
      NeoForge.EVENT_BUS.addListener((LivingDamageEvent.Post e) -> {
         if (e.getSource().getDirectEntity() instanceof ServerPlayer p && p.hasEffect(EMBER) && e.getEntity() != p) {
            e.getEntity().igniteForSeconds(4);
         }
      });
   }

   // ---- size ----

   private static int size(ServerPlayer p) {
      return p.getPersistentData().getInt(SIZE);
   }

   /** Small; big when crouching; and back to normal from either. */
   static void resize(ServerPlayer p) {
      int was = size(p), to = was != 0 ? 0 : p.isShiftKeyDown() ? 1 : -1;
      if (to > was && !room(p, to)) {
         PowerSystem.message(p, "No room to grow here");
         return;
      }
      p.getPersistentData().putInt(SIZE, to);
      PowerSystem.sound(p, SoundEvents.ILLUSIONER_MIRROR_MOVE, 1, to > was ? 0.6F : 1.7F);
      PowerSystem.message(p, to < 0 ? "Small. Use it again for normal size" : to > 0 ? "Giant. Use it again for normal size" : "Normal size");
   }

   private static float goal(int size) {
      return size < 0 ? SMALL : size > 0 ? BIG : 1;
   }

   /** Would they fit, standing where they stand, at that size? */
   private static boolean room(ServerPlayer p, int size) {
      float by = goal(size) / NOW.getOrDefault(p.getUUID(), 1F);
      AABB b = p.getBoundingBox();
      double wide = b.getXsize() * by / 2 - 0.02, high = b.getYsize() / (p.isCrouching() ? 0.83 : 1) * by;
      return p.level().noCollision(p, new AABB(p.getX() - wide, p.getY() + 0.02, p.getZ() - wide, p.getX() + wide, p.getY() + high - 0.02, p.getZ() + wide));
   }

   private static void grow(ServerPlayer p) {
      int size = size(p);
      float now = NOW.computeIfAbsent(p.getUUID(), k -> goal(size)), to = goal(size);
      if (size != 0 && p.tickCount % 20 == 0) {
         Suit suit = SuitHelper.active(p);
         boolean on = suit != null && SuitHelper.powered(p) && Running.has(p, "resize");
         if (on && !p.getAbilities().instabuild) {
            SuitData d = PowerSystem.data(p);
            int cap = SuitHelper.capacity(p, suit);
            on = d.spend(suit, cap * (size > 0 ? 0.006F : 0.003F), cap);
         }
         if (!on && (size > 0 || room(p, 0))) {      // held small for as long as there is a ceiling in the way
            p.getPersistentData().putInt(SIZE, 0);
            PowerSystem.message(p, "Back to normal size");
            return;
         }
      }
      if (now != to) {
         now = Math.abs(to - now) < 0.02F ? to : Mth.lerp(0.28F, now, to);
         NOW.put(p.getUUID(), now);
         p.serverLevel().sendParticles(ParticleTypes.ELECTRIC_SPARK, p.getX(), p.getY() + p.getBbHeight() / 2, p.getZ(), 5, now * 0.3, now * 0.6, now * 0.3, 0.05);
      }
      mark(p, Attributes.SCALE, now - 1, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL);
      boolean big = size > 0;
      mark(p, Attributes.ATTACK_DAMAGE, big ? 6 : 0, AttributeModifier.Operation.ADD_VALUE);
      mark(p, Attributes.ARMOR, big ? 4 : 0, AttributeModifier.Operation.ADD_VALUE);
      mark(p, Attributes.KNOCKBACK_RESISTANCE, big ? 0.6 : 0, AttributeModifier.Operation.ADD_VALUE);
      mark(p, Attributes.ENTITY_INTERACTION_RANGE, big ? 2 : 0, AttributeModifier.Operation.ADD_VALUE);
      mark(p, Attributes.BLOCK_INTERACTION_RANGE, big ? 2 : 0, AttributeModifier.Operation.ADD_VALUE);
      mark(p, Attributes.STEP_HEIGHT, big ? 0.65 : 0, AttributeModifier.Operation.ADD_VALUE);
      mark(p, Attributes.SAFE_FALL_DISTANCE, big ? 5 : size < 0 ? 30 : 0, AttributeModifier.Operation.ADD_VALUE);
   }

   private static void mark(ServerPlayer p, Holder<Attribute> what, double amount, AttributeModifier.Operation op) {
      AttributeInstance in = p.getAttribute(what);
      if (in == null) {
         return;
      }
      AttributeModifier old = in.getModifier(MARK);
      if (Math.abs(amount) < 1e-4) {
         if (old != null) {
            in.removeModifier(MARK);
         }
      } else if (old == null || old.amount() != amount) {
         in.addOrUpdateTransientModifier(new AttributeModifier(MARK, amount, op));
      }
   }

   /** Known on either side: the mark travels with the attribute. */
   public static boolean resized(net.minecraft.world.entity.player.Player p) {
      AttributeInstance in = p.getAttribute(Attributes.SCALE);
      return in != null && in.getModifier(MARK) != null;
   }

   // ---- blood ----

   private static void blood(ServerPlayer p) {
      float t = p.getPersistentData().getFloat(TOXIN);
      boolean counts = p.gameMode.isSurvival() && p.level().getGameRules().getBoolean(poison);
      if (counts && SuitHelper.powered(p) && SuitHelper.active(p) != null && Forge.coreIn(p) == null && SuitHelper.core(p) <= 2) {
         t += 100 / (SuitHelper.core(p) <= 1 ? SCRAP : FLUX);
      } else {
         t -= 100 / CLEAN;
      }
      set(p, counts ? t : 0);
   }

   private static void set(ServerPlayer p, float t) {
      t = Mth.clamp(t, 0, 100);
      p.getPersistentData().putFloat(TOXIN, t);
      int level = t >= 99.9F ? 2 : t >= 75 ? 1 : t >= 50 ? 0 : -1;
      MobEffectInstance now = p.getEffect(SICK);
      if (level < 0 ? now != null : now == null || now.getAmplifier() != level) {
         p.removeEffect(SICK);
         if (level >= 0) {
            p.addEffect(new MobEffectInstance(SICK, MobEffectInstance.INFINITE_DURATION, level, true, false, true));
         }
         if (p.getHealth() > p.getMaxHealth()) {
            p.setHealth(p.getMaxHealth());
         }
      }
      if (level == 2 && p.tickCount % 80 == 0 && p.getHealth() > 2) {   // it hurts, but it isn't what kills them
         p.hurt(p.damageSources().magic(), 1);
      }
      if (level >= 1 && p.tickCount % 400 == 0) {
         p.addEffect(new MobEffectInstance(MobEffects.CONFUSION, 100, 0, true, false, false));
      }
      int whole = Mth.ceil(t);
      if (!Integer.valueOf(whole).equals(TOLD.put(p.getUUID(), whole))) {
         JsonObject o = new JsonObject();
         o.addProperty("t", "toxin");
         o.addProperty("v", whole);
         Forge.send(p, o);
      }
   }

   /** Takes the poison out, and the fire with it. */
   static boolean flush(ServerPlayer p) {
      if (p.getPersistentData().getFloat(TOXIN) < 1 && !p.hasEffect(EMBER)) {
         PowerSystem.message(p, "Nothing to flush out");
         return false;
      }
      set(p, 0);
      p.removeEffect(EMBER);
      p.removeEffect(MobEffects.CONFUSION);
      p.serverLevel().sendParticles(ParticleTypes.SNOWFLAKE, p.getX(), p.getY() + 1, p.getZ(), 40, 0.4, 0.7, 0.4, 0.03);
      PowerSystem.sound(p, SoundEvents.BREWING_STAND_BREW, 1, 1.4F);
      PowerSystem.message(p, "Your blood is clean");
      return true;
   }

   // ---- the serum ----

   static boolean ember(ServerPlayer p) {
      if (p.hasEffect(EMBER)) {
         PowerSystem.message(p, "The serum is already working");
         return false;
      }
      p.addEffect(new MobEffectInstance(EMBER, 3600, 0, false, false, true));
      p.addEffect(new MobEffectInstance(MobEffects.FIRE_RESISTANCE, 3600, 0, false, false, false));
      Running.pulse(p, 4, 4, 0.8);
      PowerSystem.sound(p, SoundEvents.FIRECHARGE_USE, 1, 0.7F);
      return true;
   }

   private static void burn(ServerPlayer p) {
      if (!p.hasEffect(EMBER)) {
         return;
      }
      p.serverLevel().sendParticles(ParticleTypes.SMALL_FLAME, p.getX(), p.getY() + p.getBbHeight() / 2, p.getZ(), 6, 0.25, 0.5, 0.25, 0.01);
      if (p.isInWaterRainOrBubble()) {                // water and that much heat don't agree
         p.serverLevel().sendParticles(ParticleTypes.CLOUD, p.getX(), p.getY() + 1, p.getZ(), 6, 0.3, 0.5, 0.3, 0.02);
         if (p.isInWater() && p.tickCount % 40 == 0 && p.getHealth() > 2) {
            p.hurt(p.damageSources().magic(), 1);
         }
      } else if (p.tickCount % 40 == 0) {
         p.heal(1);
      }
   }
}
