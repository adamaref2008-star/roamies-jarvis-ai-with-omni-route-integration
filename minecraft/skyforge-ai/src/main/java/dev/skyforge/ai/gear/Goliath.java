package dev.skyforge.ai.gear;

import com.google.gson.JsonObject;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.weapon.Weapons;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Supplier;
import net.minecraft.core.BlockPos;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.item.FallingBlockEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.CommonHooks;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.common.util.BlockSnapshot;
import net.neoforged.neoforge.common.util.TriState;
import net.neoforged.neoforge.event.EventHooks;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.entity.living.LivingFallEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.entity.player.AttackEntityEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

/**
 * The Goliath Frame: a walking machine that builds itself round the suit. It hits like a truck, breaks any fall, lifts blocks and creatures
 * over its head and can't fly. Whether it is out is one bit beside the suit's shape (Stance); motion/GoliathLook.java draws it.
 */
public final class Goliath {
   private static final DeferredRegister<DataComponentType<?>> PARTS = DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, "skyforge");
   /** The block held overhead. It lives on the chest piece, so it is saved with it and can't be lost. */
   private static final Supplier<DataComponentType<BlockState>> LOAD = PARTS.register("goliath_load",
      () -> DataComponentType.<BlockState>builder().persistent(BlockState.CODEC).networkSynchronized(ByteBufCodecs.idMapper(Block.BLOCK_STATE_REGISTRY)).build());

   private static final class Now {
      float fall;
      int punch = -10, slam, wait;
      Entity foe;
      LivingEntity held;
      boolean busy, crouched;
   }

   private record Thrown(FallingBlockEntity what, ServerPlayer by, float hurt, List<Entity> hit) {
   }

   private static final Map<UUID, Now> ALL = new HashMap<>();
   private static final List<Thrown> AIR = new ArrayList<>();

   private Goliath() {
   }

   static void register(IEventBus bus) {
      PARTS.register(bus);
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> ALL.remove(e.getEntity().getUUID()));
      NeoForge.EVENT_BUS.addListener((net.neoforged.neoforge.event.server.ServerStoppedEvent e) -> {
         ALL.clear();
         AIR.clear();
      });
      NeoForge.EVENT_BUS.addListener((net.neoforged.neoforge.event.tick.ServerTickEvent.Post e) -> fly());
      NeoForge.EVENT_BUS.addListener(EventPriority.LOW, (LivingFallEvent e) -> {
         if (on(e.getEntity())) {
            e.setDamageMultiplier(0);
         }
      });
      NeoForge.EVENT_BUS.addListener((AttackEntityEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && on(p)) {
            of(p).punch = p.server.getTickCount();
            of(p).foe = e.getTarget();
         }
      });
      NeoForge.EVENT_BUS.addListener(Goliath::punch);
      NeoForge.EVENT_BUS.addListener((LivingIncomingDamageEvent e) -> {
         // what is held overhead can't bite the one holding it
         if (e.getEntity() instanceof ServerPlayer p && e.getSource().getEntity() != null && e.getSource().getEntity() == of(p).held) {
            e.setCanceled(true);
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerInteractEvent.LeftClickBlock e) -> {
         Player p = e.getEntity();
         if (!on(p)) {
            return;
         }
         if (load(p) != null) {
            e.setCanceled(true);                        // the swing throws it
         } else if (p.isShiftKeyDown() && p.getMainHandItem().isEmpty()) {
            e.setCanceled(true);
            if (p instanceof ServerPlayer s && e.getAction() == PlayerInteractEvent.LeftClickBlock.Action.START) {
               stomp(s);
            }
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerInteractEvent.RightClickBlock e) -> {
         Player p = e.getEntity();
         if (!on(p) || e.getHand() != InteractionHand.MAIN_HAND) {
            return;
         }
         boolean full = load(p) != null;
         if (!full && !(p.isShiftKeyDown() && p.getMainHandItem().isEmpty())) {
            return;
         }
         e.setUseBlock(TriState.FALSE);
         e.setCancellationResult(InteractionResult.sidedSuccess(p.level().isClientSide));
         e.setCanceled(true);
         if (p instanceof ServerPlayer s && s.server.getTickCount() >= of(s).wait) {
            of(s).wait = s.server.getTickCount() + 6;
            if (full) {
               put(s, e.getPos().relative(e.getFace()));
            } else {
               lift(s, e.getPos());
            }
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerInteractEvent.EntityInteract e) -> {
         Player p = e.getEntity();
         if (!on(p) || e.getHand() != InteractionHand.MAIN_HAND || !p.isShiftKeyDown() || !p.getMainHandItem().isEmpty() || !(e.getTarget() instanceof LivingEntity foe)) {
            return;
         }
         e.setCancellationResult(InteractionResult.sidedSuccess(p.level().isClientSide));
         e.setCanceled(true);
         if (p instanceof ServerPlayer s) {
            grab(s, foe);
         }
      });
   }

   private static Now of(ServerPlayer p) {
      return ALL.computeIfAbsent(p.getUUID(), k -> new Now());
   }

   public static boolean on(LivingEntity e) {
      return Stance.framed(e);
   }

   /** The block over their head, or null. */
   public static BlockState load(LivingEntity e) {
      return on(e) ? SuitHelper.socket(e).get(LOAD.get()) : null;
   }

   /** The module's key. */
   static void toggle(ServerPlayer p) {
      if (on(p)) {
         down(p, false);
         return;
      }
      Stance.frame(p, true);
      SuitData d = PowerSystem.data(p);
      if (d.flying) {                                   // called in the air it drops out of the sky with you
         PowerSystem.setFlying(p, false);
         Vec3 v = p.getDeltaMovement();
         p.setDeltaMovement(v.x * 0.6, Math.min(v.y, -0.9), v.z * 0.6);
         p.hurtMarked = true;
      }
      PowerSystem.sound(p, ModContent.SERVO.get(), 1, 0.5F);
      PowerSystem.sound(p, SoundEvents.BEACON_ACTIVATE, 0.9F, 0.6F);
      PowerSystem.message(p, "Goliath Frame: crouch and right-click with an empty hand to lift");
   }

   /** Folds it away, or lets it fall apart when the power is gone. Whatever it held is put down first. */
   private static void down(ServerPlayer p, boolean broken) {
      drop(p);
      Stance.frame(p, false);
      if (broken) {
         tell(p, "fall", 0);
         PowerSystem.sound(p, ModContent.SHUTDOWN.get(), 1, 0.6F);
         PowerSystem.sound(p, SoundEvents.ANVIL_LAND, 0.6F, 0.6F);
         PowerSystem.message(p, "Goliath Frame: out of power");
      } else {
         PowerSystem.sound(p, ModContent.SERVO.get(), 1, 0.8F);
      }
   }

   static void tick(ServerPlayer p) {
      if (p.tickCount % 5 == 0) {
         boolean on = on(p);
         Stance.mark(p, Attributes.STEP_HEIGHT, on ? 0.6F : 0, AttributeModifier.Operation.ADD_VALUE);
         ItemStack chest = SuitHelper.socket(p);
         if (!on && chest.has(LOAD.get())) {            // the frame went away some other way
            give(p, chest.remove(LOAD.get()));
         }
      }
      if (!on(p)) {
         if (ALL.containsKey(p.getUUID())) {
            letGo(of(p));
            of(p).fall = 0;
         }
         return;
      }
      Now n = of(p);
      SuitData d = PowerSystem.data(p);
      Suit suit = SuitHelper.active(p);
      int time = p.server.getTickCount();
      if (d.flying) {
         PowerSystem.setFlying(p, false);
         PowerSystem.message(p, "The Goliath Frame is too heavy to fly");
      }
      if (time % 20 == 0) {
         if (!Running.has(p, "goliath")) {
            down(p, false);
            return;
         }
         if (!p.getAbilities().instabuild && !d.spend(suit, upkeep(p, suit), SuitHelper.capacity(p, suit))) {
            down(p, true);
            return;
         }
      }
      if (p.onGround()) {
         if (n.fall > 3.5F && !p.isInWater()) {
            crash(p, 3 + Math.min(3, n.fall / 8), Math.min(20, 6 + n.fall * 0.5F));
         }
         n.fall = 0;
      } else {
         n.fall = p.isInWater() ? 0 : Math.max(n.fall, p.fallDistance);
      }
      if (n.held != null) {
         carry(p, n);
      } else if (load(p) != null && p.swinging && p.swingTime == 1 && time >= n.wait) {
         hurl(p);
      }
   }

   /** What the core makes in a second, and a share of the whole: the frame always runs it down. */
   private static float upkeep(ServerPlayer p, Suit suit) {
      float made = suit.regen * (1 + 0.25F * SuitHelper.upgrades(p).core()) * (p.onGround() ? 2 : 0.5F) * 20;
      return made + SuitHelper.capacity(p, suit) * dev.skyforge.ai.care.Care.frame();
   }

   private static void tell(ServerPlayer p, String what, int at) {
      JsonObject o = new JsonObject();
      o.addProperty("t", "goliath");
      o.addProperty("who", p.getId());
      o.addProperty("what", what);
      o.addProperty("at", at);
      Forge.show(p, o);
   }

   /** A bare blow or one with a weapon: harder, and it takes whoever stands beside the first one too. */
   private static void punch(LivingDamageEvent.Pre e) {
      if (!(e.getSource().getDirectEntity() instanceof ServerPlayer p) || !on(p)) {
         return;
      }
      Now n = of(p);
      if (n.busy || n.foe != e.getEntity() || n.punch != p.server.getTickCount()) {
         return;
      }
      LivingEntity first = e.getEntity();
      e.setNewDamage(e.getNewDamage() * 1.4F + 3);
      n.foe = null;
      n.busy = true;
      try {
         for (LivingEntity t : p.serverLevel().getEntitiesOfClass(LivingEntity.class, first.getBoundingBox().inflate(1.4, 0.5, 1.4), k -> k != first && Weapons.isTarget(p, k))) {
            t.hurt(p.damageSources().playerAttack(p), 5);
            away(p, t, 0.9);
         }
      } finally {
         n.busy = false;
      }
      away(p, first, 1.5);
      Vec3 at = first.getBoundingBox().getCenter();
      p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.EXPLOSION, at.x, at.y, at.z, 1, 0, 0, 0, 0);
      PowerSystem.sound(p, SoundEvents.MACE_SMASH_AIR, 0.9F, 0.75F);
   }

   private static void away(Player p, LivingEntity t, double hard) {
      t.knockback(hard, p.getX() - t.getX(), p.getZ() - t.getZ());
      t.hurtMarked = true;
   }

   /** Both fists into the ground. */
   private static void stomp(ServerPlayer p) {
      Now n = of(p);
      int time = p.server.getTickCount();
      Suit suit = SuitHelper.active(p);
      if (time < n.slam || !p.onGround() || !p.getAbilities().instabuild && !PowerSystem.data(p).spend(suit, 60, SuitHelper.capacity(p, suit))) {
         return;
      }
      n.slam = time + 50;
      tell(p, "stomp", 0);
      crash(p, 5, 9);
   }

   private static void crash(ServerPlayer p, float wide, float hurt) {
      tell(p, "slam", (int)(wide * 10));
      PowerSystem.sound(p, SoundEvents.MACE_SMASH_GROUND_HEAVY, 1.2F, 0.7F);
      for (LivingEntity t : p.serverLevel().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(wide, 1.5, wide), k -> Weapons.isTarget(p, k))) {
         double far = t.distanceTo(p);
         if (far <= wide + 0.5) {
            t.hurt(p.damageSources().playerAttack(p), hurt * (float)(1 - 0.5 * far / wide));
            away(p, t, 1);
            t.setDeltaMovement(t.getDeltaMovement().add(0, 0.35, 0));
         }
      }
   }

   private static Vec3 over(Player p) {
      return p.position().add(0, p.getBbHeight() + 1.25, 0).add(Vec3.directionFromRotation(0, p.yBodyRot).scale(0.25));
   }

   /** Takes a block out of the world, if the world allows it. */
   private static void lift(ServerPlayer p, BlockPos at) {
      ServerLevel level = p.serverLevel();
      BlockState s = level.getBlockState(at);
      if (s.isAir() || !p.mayBuild() || !level.mayInteract(p, at)) {
         return;
      }
      if (s.getDestroySpeed(level, at) < 0) {
         PowerSystem.message(p, "That won't move");
         return;
      }
      if (s.hasBlockEntity()) {
         PowerSystem.message(p, "That has something inside it, so it stays where it is");
         return;
      }
      if (!s.getFluidState().isEmpty() || s.getCollisionShape(level, at).isEmpty() || s.hasProperty(BlockStateProperties.DOUBLE_BLOCK_HALF) || s.hasProperty(BlockStateProperties.BED_PART)
         || s.hasProperty(BlockStateProperties.EXTENDED)) {
         PowerSystem.message(p, "The frame can't get hold of that");
         return;
      }
      if (of(p).held != null || CommonHooks.fireBlockBreak(level, p.gameMode.getGameModeForPlayer(), p, at, s).isCanceled()) {
         return;
      }
      level.removeBlock(at, false);
      SuitHelper.socket(p).set(LOAD.get(), s);
      PowerSystem.sound(p, s.getSoundType(level, at, p).getBreakSound(), 1, 0.6F);
      PowerSystem.sound(p, ModContent.SERVO.get(), 1, 0.6F);
      PowerSystem.message(p, "Swing to throw it, right-click to set it down");
   }

   private static void put(ServerPlayer p, BlockPos at) {
      ServerLevel level = p.serverLevel();
      BlockState s = load(p);
      if (s != null && place(p, level, at, s)) {
         SuitHelper.socket(p).remove(LOAD.get());
      } else {
         PowerSystem.message(p, "It won't fit there");
      }
   }

   private static boolean place(ServerPlayer p, ServerLevel level, BlockPos at, BlockState s) {
      if (!p.mayBuild() || !level.isInWorldBounds(at) || !level.mayInteract(p, at) || !level.getBlockState(at).canBeReplaced() || !s.canSurvive(level, at) || !level.isUnobstructed(s, at, CollisionContext.of(p))) {
         return false;
      }
      BlockSnapshot before = BlockSnapshot.create(level.dimension(), level, at);
      level.setBlock(at, s, Block.UPDATE_ALL);
      if (EventHooks.onBlockPlace(p, before, net.minecraft.core.Direction.UP)) {
         before.restore(net.minecraft.world.level.block.Block.UPDATE_ALL);
         return false;
      }
      PowerSystem.sound(p, s.getSoundType(level, at, p).getPlaceSound(), 1, 0.7F);
      return true;
   }

   private static void give(ServerPlayer p, BlockState s) {
      ItemStack i = s == null ? ItemStack.EMPTY : new ItemStack(s.getBlock());
      if (!i.isEmpty() && !p.getInventory().add(i)) {
         p.drop(i, false);
      }
   }

   /** Sets down whatever is overhead: in front if there is room, else into the bag. */
   private static void drop(ServerPlayer p) {
      BlockState s = load(p);
      if (s != null) {
         SuitHelper.socket(p).remove(LOAD.get());
         if (!place(p, p.serverLevel(), BlockPos.containing(p.position().add(Vec3.directionFromRotation(0, p.getYRot()).scale(1.6)).add(0, 0.1, 0)), s)) {
            give(p, s);
         }
      }
      letGo(of(p));
   }

   private static void hurl(ServerPlayer p) {
      ServerLevel level = p.serverLevel();
      BlockState s = load(p);
      BlockPos at = BlockPos.containing(over(p));
      if (!level.getBlockState(at).isAir()) {
         at = BlockPos.containing(p.getEyePosition());
      }
      if (!level.getBlockState(at).isAir()) {
         PowerSystem.message(p, "No room to throw it");
         return;
      }
      SuitHelper.socket(p).remove(LOAD.get());
      FallingBlockEntity f = FallingBlockEntity.fall(level, at, s);
      f.setDeltaMovement(p.getLookAngle().scale(1.5).add(0, 0.12, 0));
      f.hurtMarked = true;
      AIR.add(new Thrown(f, p, 8 + Math.min(8, s.getDestroySpeed(level, at) / 3), new ArrayList<>()));
      of(p).wait = p.server.getTickCount() + 8;
      tell(p, "throw", 0);
      PowerSystem.sound(p, SoundEvents.PLAYER_ATTACK_STRONG, 1, 0.5F);
   }

   /** Thrown blocks hit what they meet on the way. */
   private static void fly() {
      AIR.removeIf(t -> t.what.isRemoved() || t.by.isRemoved() || t.what.level() != t.by.level() || t.what.tickCount > 200);
      for (Thrown t : AIR) {
         Vec3 v = t.what.getDeltaMovement();
         if (v.lengthSqr() < 0.09) {
            continue;
         }
         AABB path = t.what.getBoundingBox().expandTowards(v).inflate(0.3);
         for (LivingEntity k : t.by.serverLevel().getEntitiesOfClass(LivingEntity.class, path, k -> !t.hit.contains(k) && Weapons.isTarget(t.by, k))) {
            t.hit.add(k);
            k.hurt(t.by.damageSources().playerAttack(t.by), t.hurt);
            k.knockback(1.2, -v.x, -v.z);
            k.hurtMarked = true;
            PowerSystem.sound(t.by, SoundEvents.MACE_SMASH_AIR, 0.8F, 0.7F);
         }
      }
   }

   private static void grab(ServerPlayer p, LivingEntity foe) {
      Now n = of(p);
      if (n.held != null || load(p) != null || !Weapons.isTarget(p, foe)) {
         return;
      }
      if (foe.getAttributeValue(Attributes.KNOCKBACK_RESISTANCE) >= 1 || foe.getBbWidth() > 2.2F) {
         PowerSystem.message(p, "Too heavy, even for the frame");
         return;
      }
      foe.stopRiding();
      n.held = foe;
      n.crouched = true;
      n.wait = p.server.getTickCount() + 6;
      PowerSystem.sound(p, ModContent.SERVO.get(), 1, 0.6F);
      PowerSystem.message(p, "Swing to throw them, crouch to let go");
   }

   private static void carry(ServerPlayer p, Now n) {
      LivingEntity t = n.held;
      int time = p.server.getTickCount();
      n.crouched &= p.isShiftKeyDown();                 // let the key go once before it means "let go"
      boolean again = !n.crouched && p.isShiftKeyDown();
      if (!t.isAlive() || t.level() != p.level() || t.distanceToSqr(p) > 100 || again) {
         letGo(n);
         return;
      }
      t.fallDistance = 0;
      if (t instanceof Mob m && m.getTarget() != null) {
         m.setTarget(null);
      }
      if (time >= n.wait && p.swinging && p.swingTime == 1) {
         Vec3 v = p.getLookAngle().scale(1.7);
         t.setDeltaMovement(v.x, v.y + 0.25, v.z);
         t.hurtMarked = true;
         t.hurt(p.damageSources().playerAttack(p), 4);
         tell(p, "throw", 0);
         PowerSystem.sound(p, SoundEvents.PLAYER_ATTACK_STRONG, 1, 0.5F);
         n.wait = time + 8;
         letGo(n);
         return;
      }
      Vec3 to = over(p).subtract(0, 0.35, 0).subtract(t.position()).add(p.position().subtract(p.xo, p.yo, p.zo)).scale(0.55);
      t.setDeltaMovement(to.length() > 1.5 ? to.normalize().scale(1.5) : to);
      t.hurtMarked = true;
      if (time % 10 == 0) {
         tell(p, "hold", t.getId());
      }
   }

   private static void letGo(Now n) {
      n.held = null;
   }
}
